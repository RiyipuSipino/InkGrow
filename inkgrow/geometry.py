"""Outline model and the "move / scale existing curves" offsetter.

The font stores each glyph as a union of already-merged strokes.  A stroke is
therefore no longer a closed shape: its sides are cut where another stroke
joins.  Bolding is done by moving each outline *edge* along its own outward
normal and rebuilding the joins as intersections of the moved edges.  Because
every edge keeps its original tangent directions, curves stay curves and the
only new points are the ones needed to close the joins.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pathops
from fontTools.pens.basePen import BasePen

EPS = 1e-9


def _unit(v):
    n = float(np.hypot(v[0], v[1]))
    if n < 1e-12:
        return np.array([0.0, 0.0])
    return np.asarray(v, dtype=np.float64) / n


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------


class _SegmentPen(BasePen):
    def __init__(self):
        super().__init__(None)
        self.contours = []
        self._cur = None
        self._start = None

    def _moveTo(self, pt):
        p = np.asarray(pt, float)
        self._cur = [_Seg("move", p, None, p.copy())]
        self._start = p

    def _lineTo(self, pt):
        self._cur.append(_Seg("line", np.asarray(self._cur[-1].p1, float),
                              None, np.asarray(pt, float)))

    def _qCurveToOne(self, ctrl, end):
        self._cur.append(_Seg("quad", np.asarray(self._cur[-1].p1, float),
                              np.asarray(ctrl, float), np.asarray(end, float)))

    def _curveToOne(self, c1, c2, end):
        raise NotImplementedError("cubic outlines are not supported")

    def _closePath(self):
        if self._cur:
            self.contours.append(self._cur)
        self._cur = None

    def _endPath(self):
        self._closePath()


@dataclass
class _Seg:
    kind: str
    p0: np.ndarray
    ctrl: np.ndarray | None
    p1: np.ndarray


class Node:
    __slots__ = ("pos", "incoming", "outgoing", "corner", "off_in", "off_out")

    def __init__(self, pos):
        self.pos = np.asarray(pos, dtype=np.float64)
        self.incoming = None
        self.outgoing = None
        self.corner = True
        self.off_in = 0.0
        self.off_out = 0.0

    def __repr__(self):
        return f"Node({self.pos[0]:.1f},{self.pos[1]:.1f})"


class Edge:
    __slots__ = ("start", "end", "ctrl", "samples", "off0", "off1",
                 "base_off0", "base_off1", "_contour", "_length")

    def __init__(self, start, ctrl, end):
        self.start = start
        self.end = end
        self.ctrl = None if ctrl is None else np.asarray(ctrl, dtype=np.float64)
        self.samples = []       # list of Sample
        self.off0 = 0.0
        self.off1 = 0.0
        self.base_off0 = 0.0
        self.base_off1 = 0.0
        self._contour = None
        self._length = None

    # -- geometry ---------------------------------------------------------
    def point(self, t):
        if self.ctrl is None:
            return self.start.pos + (self.end.pos - self.start.pos) * t
        mt = 1.0 - t
        return (mt * mt * self.start.pos + 2.0 * mt * t * self.ctrl
                + t * t * self.end.pos)

    def tangent(self, t):
        if self.ctrl is None:
            d = self.end.pos - self.start.pos
        else:
            d = 2.0 * ((1.0 - t) * (self.ctrl - self.start.pos)
                       + t * (self.end.pos - self.ctrl))
        return _unit(d)

    def tangent_start(self):
        if self.ctrl is None:
            return _unit(self.end.pos - self.start.pos)
        return _unit(self.ctrl - self.start.pos) if np.hypot(*(self.ctrl - self.start.pos)) > EPS \
            else _unit(self.end.pos - self.start.pos)

    def tangent_end(self):
        if self.ctrl is None:
            return _unit(self.end.pos - self.start.pos)
        return _unit(self.end.pos - self.ctrl) if np.hypot(*(self.end.pos - self.ctrl)) > EPS \
            else _unit(self.end.pos - self.start.pos)

    def chord_length(self):
        return float(np.hypot(*(self.end.pos - self.start.pos)))

    def length(self, steps=8):
        if self._length is not None:
            return self._length
        if self.ctrl is None:
            self._length = self.chord_length()
        else:
            ts = np.linspace(0.0, 1.0, steps + 1)
            pts = np.array([self.point(t) for t in ts])
            self._length = float(np.hypot(*(np.diff(pts, axis=0).T)).sum())
        return self._length


@dataclass
class Sample:
    t: float
    pos: np.ndarray
    normal: np.ndarray
    half_width: float = 0.0
    ink: float = 0.0
    gray: float = 0.0
    clearance: float = 0.0
    raw_off: float = 0.0
    off: float = 0.0


class Contour:
    def __init__(self, nodes, edges, area):
        self.nodes = nodes
        self.edges = edges
        self.area = area
        self.sign = 1.0 if area > 0 else -1.0
        # True when the contour is a counter (odd nesting depth).  The ink is
        # then on the *outside* of this contour, so "away from ink" points
        # into the counter, i.e. opposite to the away-from-interior normal.
        self.hole = False

    def outward(self, tangent):
        # normal pointing away from the contour's own interior
        away = self.sign * np.array([tangent[1], -tangent[0]], dtype=np.float64)
        return -away if self.hole else away

    def bbox(self):
        pts = [n.pos for n in self.nodes]
        a = np.array(pts)
        return a.min(axis=0), a.max(axis=0)


def _point_in_poly(poly, pt):
    x, y = pt
    x0, y0 = poly[:, 0], poly[:, 1]
    x1, y1 = np.roll(x0, -1), np.roll(y0, -1)
    cond = (y0 > y) != (y1 > y)
    if not cond.any():
        return False
    xint = x0[cond] + (y - y0[cond]) * (x1[cond] - x0[cond]) / (y1[cond] - y0[cond])
    return bool(np.count_nonzero(x < xint) & 1)


def _flatten(contour, steps=6):
    pts = []
    for e in contour.edges:
        if e.ctrl is None:
            pts.append(e.end.pos)
        else:
            for k in range(1, steps + 1):
                pts.append(e.point(k / steps))
    return np.asarray(pts, dtype=np.float64)


def assign_holes(contours):
    """Mark odd-depth contours as counters (needed for the outward normal)."""
    if not contours:
        return
    polys = [_flatten(c) for c in contours]
    areas = np.array([abs(c.area) for c in contours])
    order = np.argsort(areas)[::-1]
    for i in order:
        pt = polys[i][0]
        depth = 0
        for j in order:
            if j == i:
                continue
            if areas[j] <= areas[i]:
                break
            if _point_in_poly(polys[j], pt):
                depth += 1
        contours[i].hole = (depth % 2) == 1


def contours_from_glyph(glyph, glyphset=None):
    pen = _SegmentPen()
    glyph.draw(pen, glyphset)
    out = []
    for raw in pen.contours:
        segs = raw[1:]
        if len(segs) < 2:
            continue
        nodes = [Node(segs[0].p0)]
        edges = []
        for s in segs:
            nxt = Node(s.p1)
            e = Edge(nodes[-1], s.ctrl, nxt)
            nodes[-1].outgoing = e
            nxt.incoming = e
            edges.append(e)
            nodes.append(nxt)
        if np.hypot(*(nodes[-1].pos - nodes[0].pos)) > 1e-6:
            # open contour (rare in practice): close it with a straight line
            e = Edge(nodes[-1], None, nodes[0])
            nodes[-1].outgoing = e
            nodes[0].incoming = e
            edges.append(e)
        else:
            nodes.pop()
            edges[-1].end = nodes[0]
            nodes[0].incoming = edges[-1]
        area = _contour_area(nodes, edges)
        out.append(Contour(nodes, edges, area))
    assign_holes(out)
    return out


def _contour_area(nodes, edges):
    """Signed area of the control polygon (orientation only)."""
    pts = []
    for e in edges:
        pts.append(e.start.pos)
        if e.ctrl is not None:
            pts.append(e.ctrl)
    a = np.asarray(pts, dtype=np.float64)
    x, y = a[:, 0], a[:, 1]
    return 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


def detect_corners(contours, angle_deg=11.0):
    cos_thr = np.cos(np.deg2rad(angle_deg))
    for c in contours:
        for n in c.nodes:
            a = n.incoming
            b = n.outgoing
            if a is None or b is None:
                n.corner = True
                continue
            t_in = a.tangent_end()
            t_out = b.tangent_start()
            n.corner = float(np.dot(t_in, t_out)) < cos_thr


# ---------------------------------------------------------------------------
# Offsetting
# ---------------------------------------------------------------------------


def _line_intersection(p1, d1, p2, d2):
    """Intersect p1 + s*d1 and p2 + u*d2.  Returns (point, s, u) or None."""
    cross = d1[0] * d2[1] - d1[1] * d2[0]
    if abs(cross) < 1e-7:
        return None
    diff = p2 - p1
    s = (diff[0] * d2[1] - diff[1] * d2[0]) / cross
    u = (diff[0] * d1[1] - diff[1] * d1[0]) / cross
    return p1 + s * d1, s, u


def offset_node(node: Node, limit):
    """New position of an on-curve node, offsetting its adjacent edges."""
    a = node.incoming
    b = node.outgoing
    if a is None or b is None:
        return node.pos.copy()
    t_in = a.tangent_end()
    t_out = b.tangent_start()
    n_in = _oriented_normal(a, t_in)
    n_out = _oriented_normal(b, t_out)
    o_in = node.off_in
    o_out = node.off_out

    if not node.corner:
        o = 0.5 * (o_in + o_out)
        n = _unit(n_in + n_out)
        if np.hypot(*n) < 0.5:
            n = n_in
        return node.pos + o * n

    # corner: intersect the two offset tangent lines
    p1 = node.pos + o_in * n_in
    p2 = node.pos + o_out * n_out
    hit = _line_intersection(p1, t_in, p2, t_out)
    if hit is None:
        return node.pos + 0.5 * (o_in * n_in + o_out * n_out)
    p, s, u = hit
    # s should be <= 0 (behind the incoming tangent) and u >= 0
    if s > 2.0 * max(limit, 1.0) or u < -2.0 * max(limit, 1.0):
        return node.pos + 0.5 * (o_in * n_in + o_out * n_out)
    if np.hypot(*(p - node.pos)) > 3.0 * max(o_in, o_out, 1.0) + 1.0:
        return node.pos + 0.5 * (o_in * n_in + o_out * n_out)
    return p


def _oriented_normal(edge, tangent):
    c = getattr(edge, "_contour", None)
    if c is None:
        return np.array([tangent[1], -tangent[0]])
    return c.outward(tangent)


def new_control(edge: Edge, a_new, b_new, d_a, d_b):
    """Place the quadratic control point so both end tangents are preserved."""
    A, B, C = edge.start.pos, edge.end.pos, edge.ctrl
    if edge.ctrl is None:
        return None
    if np.hypot(*(C - A)) < 1e-6:
        return C + 0.5 * (d_a + d_b)
    if np.hypot(*(C - B)) < 1e-6:
        return C + 0.5 * (d_a + d_b)
    tA = _unit(C - A)
    tB = _unit(C - B)
    hit = _line_intersection(a_new, tA, b_new, tB)
    if hit is None:
        return C + 0.5 * (d_a + d_b)
    p, s, u = hit
    la = np.hypot(*(C - A))
    lb = np.hypot(*(C - B))
    if not (0.25 * la <= s <= 4.0 * la) or not (0.25 * lb <= u <= 4.0 * lb):
        return C + 0.5 * (d_a + d_b)
    return p


def align_vertical_stems(source, output, params, em=2048.0):
    """Straighten a vertical stem whose segments meet at different offsets.

    A vertical side is split by horizontals.  At each corner the two offset
    lines are intersected; when the neighbouring edge is a diagonal (a 撇/捺
    root) or a short connector, that intersection can pull the corner inward
    relative to the straight body of the stem.  The result is a stem that
    narrows at the root and is visibly uneven between its upper and lower
    segments.

    Group the source-vertical edges by their source x and outward sign, chain
    the y ranges, and align every endpoint to the median output x of the
    chain.  Tapered diagonals are untouched; only the shared vertical
    endpoints move.
    """
    if not getattr(params, "vertical_align", False):
        return
    gap = params.continuity_gap_em * em
    items = []
    for ci, (sc, oc) in enumerate(zip(source, output)):
        for ei, (se, oe) in enumerate(zip(sc.edges, oc.edges)):
            if se.ctrl is not None or oe.ctrl is not None:
                continue
            t = se.tangent(0.5)
            if abs(t[0]) > 0.08 or abs(t[1]) < 0.9:
                continue
            if se.length() < 0.10 * em:
                continue
            n = sc.outward(t)
            sign = 1 if n[0] > 0.0 else -1
            x = 0.5 * (se.start.pos[0] + se.end.pos[0])
            y0, y1 = sorted((se.start.pos[1], se.end.pos[1]))
            items.append((ci, round(float(x)), sign, y0, y1, oe, se))
    groups = {}
    for it in items:
        groups.setdefault((it[0], it[1], it[2]), []).append(it)
    for arr in groups.values():
        arr.sort(key=lambda z: z[3])
        chains = [[arr[0]]]
        for it in arr[1:]:
            if it[3] - chains[-1][-1][4] <= gap:
                chains[-1].append(it)
            else:
                chains.append([it])
        for ch in chains:
            # A single edge is not a split stem.  Only align stems that have
            # at least two substantial segments cut apart inside one contour,
            # and where a facing endpoint really joins a diagonal root.
            if len(ch) < 2:
                continue
            root_split = False
            for it in ch:
                se = it[6]
                for node in (se.start, se.end):
                    other = (node.incoming if node.outgoing is se
                             else node.outgoing)
                    if other is None:
                        continue
                    ot = (other.tangent_start() if other.start is node
                          else other.tangent_end())
                    if abs(ot[0]) >= 0.3 and abs(ot[1]) >= 0.3:
                        root_split = True
                        break
                if root_split:
                    break
            if not root_split:
                continue
            xs = []
            for it in ch:
                xs.extend((it[5].start.pos[0], it[5].end.pos[0]))
            if not xs or max(xs) - min(xs) < 4.0:
                continue
            target = float(np.median(xs))
            for it in ch:
                oe = it[5]
                oe.start.pos[0] = target
                oe.end.pos[0] = target


def shift_turn_tips(contours, params, em=2048.0):
    """Move the right apex of a short 橫折撇 triangle slightly right.

    Only an output corner whose two incident edges are short and have
    near-vertical tangents at the apex is treated.  This is the small triangular
    serif at the turn; moving its apex right restores the tip without touching
    the horizontal or the 撇 body.
    """
    if getattr(params, "turn_tip_em", 0.0) <= 0.0:
        return
    max_y = max((n.pos[1] for c in contours for n in c.nodes), default=0.0)
    for c in contours:
        for n in c.nodes:
            if n.incoming is None or n.outgoing is None:
                continue
            inc, out = n.incoming, n.outgoing
            t1 = inc.tangent_end()
            t2 = out.tangent_start()
            if abs(t1[0]) > 0.2 or abs(t2[0]) > 0.2:
                continue
            p1n = inc.start
            p2n = out.end
            p1 = p1n.pos
            p2 = p2n.pos
            if p1[0] >= n.pos[0] or p2[0] >= n.pos[0]:
                continue
            # A 撇 root can present the same short vertical triangle as a
            # 横折 tip.  A real turn tip is the apex of two diagonal serif
            # edges pointing in opposite directions.  A vertical-pair apex
            # is a stem-top serif; keep those away from the glyph top so a
            # 撇 head is not shifted, but preserve middle vertical stems
            # (东/车).
            o1 = p1n.incoming if p1n.outgoing is inc else p1n.outgoing
            o2 = p2n.outgoing if p2n.incoming is out else p2n.incoming
            if o1 is None or o2 is None:
                continue
            t1o = (o1.tangent_start() if o1.start is p1n
                   else o1.tangent_end())
            t2o = (o2.tangent_start() if o2.start is p2n
                   else o2.tangent_end())
            vertical_pair = (abs(t1o[0]) < 0.2 and abs(t1o[1]) > 0.8
                             and abs(t2o[0]) < 0.2 and abs(t2o[1]) > 0.8)
            if vertical_pair:
                if n.pos[1] > max_y - 0.20 * em:
                    continue
            else:
                if not (abs(t1o[0]) > 0.2 and abs(t1o[1]) > 0.2
                        and abs(t2o[0]) > 0.2 and abs(t2o[1]) > 0.2):
                    continue
                if (t1o[0] * t2o[0] >= 0.0
                        or t1o[1] * t2o[1] >= 0.0):
                    continue
            if inc.length() > 0.25 * em or out.length() > 0.25 * em:
                continue
            n.pos[0] = n.pos[0] + params.turn_tip_em * em


def uniform_vertical_offsets(contours, params, em=2048.0):
    """Use one offset along a long near-vertical edge.

    Local ink/clearance probes can make a single vertical side grow more at
    one end than the other.  Take the median sample offset and apply it to the
    whole edge.  The source shape's intended width is preserved; only the
    probe-induced top/bottom step is removed.
    """
    if not getattr(params, "vertical_uniform", False):
        return
    for c in contours:
        for e in c.edges:
            if not e.samples:
                continue
            t = e.tangent(0.5)
            if abs(t[0]) > 0.20 or abs(t[1]) < 0.8:
                continue
            # Only slightly slanted near-vertical sides (e.g. the right side
            # of 鳥's 横折鉤); pure verticals keep their own local growth.
            if abs(t[0]) <= 0.02:
                continue
            if e.length() < 0.15 * em:
                continue
            vals = [s.off for s in e.samples]
            if not vals:
                continue
            target = float(np.median(vals))
            for s in e.samples:
                s.off = target
            e.off0 = e.off1 = target


def redistribute_stroke_centers(contours, params, em=2048.0):
    """Redistribute each stroke's growth toward its inner side.

    The total offset of a stroke pair is kept constant: the outer side gets
    less and the inner side gets more.  The bias is linear in the distance of
    the stroke center from the glyph center, so central strokes stay 50/50 and
    outermost strokes receive the full ``center_shift_ratio``.
    """
    ratio = getattr(params, "center_shift_ratio", 0.0)
    if ratio <= 0.0:
        return
    pts = [n.pos for c in contours for n in c.nodes]
    if not pts:
        return
    xmin = min(p[0] for p in pts)
    xmax = max(p[0] for p in pts)
    ymin = min(p[1] for p in pts)
    ymax = max(p[1] for p in pts)
    lo = (xmin, ymin)
    hi = (xmax, ymax)
    half = ((xmax - xmin) * 0.5, (ymax - ymin) * 0.5)
    for axis in (0, 1):
        other = 1 - axis
        candidates = []
        for e in (edge for c in contours for edge in c.edges):
            if not e.samples:
                continue
            n = e.samples[len(e.samples) // 2].normal
            if abs(float(n[axis])) < 0.7:
                continue
            min_len = (0.05 if axis == 0 else 0.10) * em
            if e.length() < min_len:
                continue
            a0 = float(e.start.pos[axis])
            a1 = float(e.end.pos[axis])
            b0 = float(e.start.pos[other])
            b1 = float(e.end.pos[other])
            candidates.append((e, 1.0 if n[axis] > 0 else -1.0,
                               a0, a1, min(b0, b1), max(b0, b1),
                               0.25 * (e.off0 + e.off1 + e.off0 + e.off1)))
        candidates.sort(key=lambda item: item[0].length(), reverse=True)
        used = set()
        pairs = []
        edge_delta = {}
        for i, first in enumerate(candidates):
            if id(first[0]) in used:
                continue
            e1, s1, a10, a11, b10, b11, _ = first
            best = None
            for j, second in enumerate(candidates):
                if i == j:
                    continue
                e2, s2, a20, a21, b20, b21, _ = second
                if id(e2) in used or s1 == s2:
                    continue
                overlap = min(b11, b21) - max(b10, b20)
                if overlap <= 0.4 * min(abs(a11 - a10), abs(a21 - a20)):
                    continue
                dist = abs(0.5 * (a10 + a11) - 0.5 * (a20 + a21))
                if dist > 0.35 * em:
                    continue
                score = (dist, -overlap)
                if best is None or score < best[0]:
                    best = (score, j, second)
            if best is None:
                continue
            j = best[1]
            e2, s2, a20, a21, b20, b21, _ = best[2]
            used.add(id(e1))
            used.add(id(e2))
            m1 = 0.5 * (a10 + a11)
            m2 = 0.5 * (a20 + a21)
            if abs(m1 - m2) < 1e-6:
                continue
            if m1 < m2:
                s1, s2 = -1.0, 1.0
            else:
                s1, s2 = 1.0, -1.0
            c_mid = 0.5 * (m1 + m2)
            g_mid = 0.5 * (lo[axis] + hi[axis])
            if abs(c_mid - g_mid) < 1e-6:
                continue
            dir_in = 1.0 if c_mid < g_mid else -1.0
            base = 0.25 * (e1.off0 + e1.off1 + e2.off0 + e2.off1)
            pairs.append((e1, s1, e2, s2, c_mid, g_mid, dir_in, base))
        # The outermost stroke pair gets the full ratio; the center gets 0.
        # If the only pair is already near the center (e.g. 十), the bbox
        # floor keeps it near 50/50 instead of normalizing it to "edge".
        max_d = max((abs(p[4] - p[5]) for p in pairs), default=0.0)
        ref = max(max_d, 0.25 * half[axis])
        if ref <= 0.0:
            continue
        for e1, s1, e2, s2, c_mid, g_mid, dir_in, base in pairs:
            bias = ratio * base * abs(c_mid - g_mid) / ref
            if bias <= 0.0:
                continue
            edge_delta[id(e1)] = s1 * dir_in * bias
            edge_delta[id(e2)] = s2 * dir_in * bias
        # A vertical side split by horizontals (日/目/田) must get one
        # consistent delta over all its segments; otherwise the stem steps.
        groups = []
        for cand in sorted(candidates, key=lambda c: (c[1], 0.5 * (c[2] + c[3]))):
            e, side, a0, a1, b0, b1, _ = cand
            pos = 0.5 * (a0 + a1)
            if groups and groups[-1][0] == side and abs(
                    pos - groups[-1][1]) <= 0.03 * em:
                groups[-1][2].append(e)
            else:
                groups.append([side, pos, [e]])
        for side, pos, edges in groups:
            vals = [edge_delta[id(e)] for e in edges if id(e) in edge_delta]
            if not vals:
                continue
            vals.sort()
            target = vals[len(vals) // 2]
            if abs(target) <= 1e-9:
                continue
            for e in edges:
                e.off0 += target
                e.off1 += target
                for sample in e.samples:
                    sample.off += target


def preserve_thick_roots(source, output, params, em=2048.0):
    """Protect a major diagonal root from being shaved by a junction.

    A root is classified as a thick 撇 only when several conservative
    conditions all hold:

    * the edge at the node is a major diagonal (20-70 degrees);
    * the root is its upper endpoint;
    * the adjacent edge is a sufficiently long horizontal stroke;
    * the angle between the two incident slopes is 20-80 degrees;
    * the local root ink is at least ``pie_root_min_ink * k``;
    * the lower end is a pointed 撇 tip, not a 撇折 fold;
    * the opposite side of the same 撇 has a vertical-root pair.

    Only 撇 roots are considered.  When the conservative root criteria hold,
    the output root node is moved outward horizontally by ``pie_root_boost_em``.
    The y coordinate is kept because the shared node also belongs to a
    horizontal stroke.  This makes the 撇 root thicker without tilting that
    horizontal; 捺, tips, short connectors and thin diagonals are untouched.
    """
    if not getattr(params, "root_preserve", False):
        return
    k = params.k
    if k <= 0.0:
        return
    for sc, oc in zip(source, output):
        def candidate(sn, only_horizontal):
            inc, out = sn.incoming, sn.outgoing
            if inc is None or out is None:
                return None
            cands = []
            for e in (inc, out):
                if e.start is sn:
                    t = e.tangent_start()
                    other_end = e.end
                    other = out if e is inc else inc
                elif e.end is sn:
                    t = e.tangent_end()
                    other_end = e.start
                    other = out if e is inc else inc
                else:
                    continue
                if abs(t[0]) < 0.2 or abs(t[1]) < 0.3:
                    continue
                if sn.pos[1] <= other_end.pos[1]:
                    continue
                cands.append((e, t, other, other_end))
            if len(cands) != 1:
                return None
            e, t, other, other_end = cands[0]
            if other is None:
                return None
            ot = (other.tangent_start() if other.start is sn
                  else other.tangent_end())
            horizontal = abs(ot[1]) < 0.2 and abs(ot[0]) > 0.7
            if only_horizontal and not horizontal:
                return None
            if not horizontal:
                return None
            if other_end.pos[0] >= sn.pos[0]:
                return None
            if other.length() < params.pie_root_other_len_em * em:
                return None
            if e.length() < params.pie_root_min_len_em * em:
                return None
            ang = float(np.degrees(np.arccos(
                np.clip(abs(float(np.dot(t, ot))), 0.0, 1.0))))
            if not (params.pie_root_min_angle_deg <= ang
                    <= params.pie_root_max_angle_deg):
                return None
            diag_ang = float(np.degrees(np.arctan2(abs(t[1]), abs(t[0]))))
            if not (params.pie_root_diag_min_deg <= diag_ang
                    <= params.pie_root_diag_max_deg):
                return None
            if not e.samples:
                return None
            # The lower end must be a pointed 撇 tip.  If it joins a
            # horizontal fold (撇折), this is not a standalone 撇 root.
            tip = other_end
            tip_other = (tip.incoming if tip.outgoing is e
                         else tip.outgoing)
            if tip_other is None:
                return None
            tt = (tip_other.tangent_start() if tip_other.start is tip
                  else tip_other.tangent_end())
            if abs(tt[0]) < 0.3 or abs(tt[1]) < 0.3:
                return None
            s = e.samples[0] if e.start is sn else e.samples[-1]
            if s.ink < params.pie_root_min_ink * k:
                return None
            return e, t, other, other_end, s, ang, diag_ang, tip, tt

        def has_vertical_pair(sn, e, t):
            """True when the opposite side of this 撇 has a vertical root."""
            for node in sc.nodes:
                for e2 in (node.incoming, node.outgoing):
                    if e2 is None or e2 is e:
                        continue
                    t2 = (e2.tangent_start() if e2.start is node
                          else e2.tangent_end())
                    if abs(t2[0]) < 0.3 or abs(t2[1]) < 0.3:
                        continue
                    other2 = (node.outgoing if e2 is node.incoming
                              else node.incoming)
                    if other2 is None:
                        continue
                    tip2 = (e2.end if e2.start is node else e2.start)
                    if node.pos[1] <= tip2.pos[1]:
                        continue
                    if float(np.dot(t, t2)) >= -0.5:
                        continue
                    if np.hypot(*(node.pos - sn.pos)) > params.pie_root_pair_em * em:
                        continue
                    ot2 = (other2.tangent_start() if other2.start is node
                           else other2.tangent_end())
                    if abs(ot2[0]) < 0.2 and abs(ot2[1]) > 0.7:
                        if other2.length() >= 0.10 * em:
                            return True
            return False

        # Only act in a contour that has a qualifying long-horizontal root
        # paired with the vertical side of the same 撇.
        if not any((lambda r: r is not None and has_vertical_pair(sn, r[0], r[1]))(
                candidate(sn, True)) for sn in sc.nodes):
            continue
        for sn, on in zip(sc.nodes, oc.nodes):
            res = candidate(sn, False)
            if res is None:
                continue
            e, t, other, other_end, s, ang, diag_ang, tip, tt = res
            if not has_vertical_pair(sn, e, t):
                continue
            # Push the root outward.  Both root corners of the 撇 move away
            # from the stroke interior, making the root thicker.
            n = sc.outward(t)
            # Move only the horizontal component: the shared root node also
            # belongs to the horizontal stroke, and changing its y would tilt
            # that horizontal.  x-only keeps the horizontal level.
            on.pos[0] = on.pos[0] + n[0] * (params.pie_root_boost_em * em)


def offset_contours(contours, limit=80.0):
    """Return new contours (nodes + controls) offset by the node offsets."""
    result = []
    for c in contours:
        for e in c.edges:
            e._contour = c
        for n in c.nodes:
            n.off_in = n.incoming.off1 if n.incoming is not None else 0.0
            n.off_out = n.outgoing.off0 if n.outgoing is not None else 0.0
        positions = [offset_node(n, limit) for n in c.nodes]
        # rebuild edges with shared endpoints
        new_edges = []
        new_nodes = [Node(p) for p in positions]
        for i, e in enumerate(c.edges):
            a = new_nodes[i]
            b = new_nodes[(i + 1) % len(new_nodes)]
            ctrl = new_control(e, a.pos, b.pos, a.pos - e.start.pos, b.pos - e.end.pos)
            ne = Edge(a, ctrl, b)
            a.outgoing = ne
            b.incoming = ne
            new_edges.append(ne)
        area = _contour_area(new_nodes, new_edges)
        result.append(Contour(new_nodes, new_edges, area))
    return result


def contours_to_path(contours, positions=None):
    path = pathops.Path()
    pen = path.getPen()
    for c in contours:
        pen.moveTo(tuple(c.nodes[0].pos))
        for e in c.edges:
            if e.ctrl is None:
                pen.lineTo(tuple(e.end.pos))
            else:
                pen.qCurveTo(tuple(e.ctrl), tuple(e.end.pos))
        pen.closePath()
    return path


def clean_path(path):
    return pathops.simplify(path, fix_winding=True, keep_starting_points=False,
                            clockwise=True)


def path_contour_areas(path):
    areas = []
    for segs in path.contours:
        pts = []
        for verb, args in segs:
            if verb in (pathops.PathVerb.MOVE, pathops.PathVerb.LINE):
                pts.append(args[0])
            elif verb == pathops.PathVerb.QUAD:
                pts.append(args[1])
        if len(pts) > 2 and pts[0] == pts[-1]:
            pts = pts[:-1]
        if len(pts) < 3:
            continue
        a = 0.0
        for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
            a += x0 * y1 - x1 * y0
        areas.append(a / 2.0)
    return areas


def path_hole_count(path, min_area=300.0):
    return sum(1 for a in path_contour_areas(path) if a > min_area)


def path_from_glyph(glyph, glyphset=None):
    contours = contours_from_glyph(glyph, glyphset)
    return contours_to_path(contours), contours
