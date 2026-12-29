"""Heavy-only 橫折 serif-tip extension (v2 fork).

The serif's right tip is a small group of nodes/controls, not a single
corner.  Translate the tip group to the right and leave its foot node on the
vertical, so the serif's underside becomes a shallow ledge into the stem.
The vertical's own side and offset are left untouched.
"""

from __future__ import annotations

from typing import NamedTuple

import numpy as np

MAX_TIP_EDGES = 4


class SerifTip(NamedTuple):
    """A detected 橫折 serif tip and the source-contour group it moves."""

    contour: int
    node: int
    outgoing: bool
    e_v: float
    nodes: tuple[int, ...]
    edges: tuple[int, ...]


def _is_vertical(t):
    return abs(t[0]) < 0.2 and abs(t[1]) > 0.8


def _is_horizontal(t):
    return abs(t[1]) < 0.2 and abs(t[0]) > 0.8


def _is_sloped(t):
    return abs(t[0]) >= 0.3 and abs(t[1]) >= 0.2


def _sector(raster, pos):
    ang = np.linspace(0.0, 2.0 * np.pi, 72, endpoint=False)
    dirs = np.stack([np.cos(ang), np.sin(ang)], axis=1)
    pts = pos[None, :] + 8.0 * dirs
    return float((raster.sample(raster.alpha, pts) > 0.5).mean()) * 360.0


def _other(edge, node):
    return edge.end if edge.start is node else edge.start


def _edge_tangent_at(edge, node):
    return edge.tangent_end() if edge.end is node else edge.tangent_start()


def _tip_group(c, n, serif):
    nodes = [n]
    edges = [serif]
    cur = serif
    node = n
    for _ in range(MAX_TIP_EDGES):
        nxt_node = _other(cur, node)
        if nxt_node is n:
            break
        nodes.append(nxt_node)
        nxt = nxt_node.outgoing if nxt_node.incoming is cur else nxt_node.incoming
        if nxt is None or nxt is cur:
            break
        t1 = _edge_tangent_at(cur, nxt_node)
        t2 = _edge_tangent_at(nxt, nxt_node)
        if abs(float(np.dot(t1, t2))) < 0.55:
            break
        if _is_vertical(t2) or abs(t2[1]) < 0.2:
            break
        edges.append(nxt)
        cur = nxt
        node = nxt_node
    return nodes, edges


def find_serif_tips(contours, raster, params, em=2048.0):
    tips = []
    for ci, c in enumerate(contours):
        if c.hole:
            continue
        for ni, n in enumerate(c.nodes):
            if not n.corner or n.incoming is None or n.outgoing is None:
                continue
            a, b = n.incoming, n.outgoing
            ta, tb = a.tangent_end(), b.tangent_start()
            va, vb = _is_vertical(ta), _is_vertical(tb)
            ha, hb = _is_horizontal(ta), _is_horizontal(tb)
            sa, sb = _is_sloped(ta), _is_sloped(tb)
            if (va and sb) or (sa and vb):
                vertical, serif = (a, b) if (va and sb) else (b, a)
                stem_vertical = True
            elif (ha and sb) or (sa and hb):
                vertical, serif = (a, b) if (ha and sb) else (b, a)
                stem_vertical = False
            else:
                continue
            if min(max(vertical.off0, vertical.off1),
                   max(serif.off0, serif.off1)) < params.serif_tip_min_off:
                continue
            vt = vertical.tangent_end() if vertical.end is n else vertical.tangent_start()
            if stem_vertical:
                nrm = c.outward(vt)
                if nrm[0] < params.serif_tip_normal_x:
                    continue
            if _sector(raster, n.pos) <= 180.0:
                continue
            # A real serif foot is a short triangular group.  The sector
            # test alone also accepts deep junctions (sector near 360), and
            # moving those makes a 撇腹 / junction bulge; require a short
            # group as well.
            nodes, group_edges = _tip_group(c, n, serif)
            if (sum(e.length() for e in group_edges)
                    > params.serif_tip_max_group_em * em):
                continue
            # Snapshot the group while the serif edge still has its source
            # direction.  After offsetting, the short serif edge can rotate
            # toward vertical (its two ends receive different offsets), which
            # would make _tip_group stop at the foot and leave the apex behind.
            tips.append(SerifTip(
                ci, ni, vertical is n.outgoing,
                max(vertical.off0, vertical.off1),
                tuple(c.nodes.index(nd) for nd in nodes),
                tuple(c.edges.index(e) for e in group_edges)))
    return tips


def apply_serif_tips(new_contours, tips, params, em=2048.0):
    # Resolve the stored source-contour indices against the offset contours;
    # offset_contours preserves node/edge order.
    specs = []
    for tip in tips:
        c = new_contours[tip.contour]
        n = c.nodes[tip.node]
        specs.append((c, n, tip.outgoing, tip.e_v,
                      [c.nodes[i] for i in tip.nodes],
                      [c.edges[i] for i in tip.edges]))
    made = 0
    for c, n, outgoing, e_v, nodes, edges in specs:
        vert = n.outgoing if outgoing else n.incoming
        if vert is None or vert.ctrl is not None:
            continue
        if not (_is_vertical(vert.tangent_start())
                or _is_horizontal(vert.tangent_start())):
            continue
        dx = min(max(params.serif_tip_em * em,
                     params.serif_tip_ratio * e_v), 1.5 * e_v)
        # Move the tip nodes but leave the foot node n on the stem.  The
        # underside edge then runs from the moved serif down to the stem's
        # own edge, as the reference Bold does; moving the foot too and
        # splitting the stem instead leaves a steep bevel and a small lip.
        for nd in nodes[1:]:
            nd.pos = nd.pos + np.array([dx, 0.0])
        for e in edges:
            if e.ctrl is not None:
                e.ctrl = e.ctrl + np.array([dx, 0.0])
        made += 1
    return made
