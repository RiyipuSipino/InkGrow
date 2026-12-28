"""Heavy-only 橫折 serif-tip extension (v2 fork).

The serif's right tip is a small group of nodes/controls, not a single
corner.  Translate the whole group to the right; split the vertical just
below it so the vertical's side stays at its full offset.  No ink is
removed from the vertical.
"""

from __future__ import annotations

import numpy as np

from . import geometry

MAX_TIP_EDGES = 4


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
            # A real 橫折 serif is a short triangular group.  When the
            # following edges run along a long 撇/捺, this is a stroke
            # junction, not a serif tip; moving it makes a 撇腹 bulge.
            _nodes, group_edges = _tip_group(c, n, serif)
            if (sum(e.length() for e in group_edges)
                    > params.serif_tip_max_group_em * em):
                continue
            tips.append((ci, ni, vertical is n.outgoing,
                         max(vertical.off0, vertical.off1)))
    return tips


def _rebuild_nodes(contour):
    contour.nodes = [contour.edges[0].start] + [e.end for e in contour.edges[:-1]]


def apply_serif_tips(new_contours, tips, params, em=2048.0):
    made = 0
    for ci, ni, outgoing, e_v in tips:
        c = new_contours[ci]
        n = c.nodes[ni]
        vert = n.outgoing if outgoing else n.incoming
        serif = n.incoming if outgoing else n.outgoing
        if vert is None or serif is None or vert.ctrl is not None:
            continue
        if not (_is_vertical(vert.tangent_start())
                or _is_horizontal(vert.tangent_start())):
            continue
        nodes, edges = _tip_group(c, n, serif)
        L = vert.length()
        length = min(params.serif_tip_em * em, 0.5 * L)
        if L < 2.0 * length or length < 2.0:
            continue
        t = length / L if vert.start is n else 1.0 - length / L
        m = geometry.Node(vert.start.pos + (vert.end.pos - vert.start.pos) * t)
        m.corner = False
        e1 = geometry.Edge(vert.start, None, m)
        e2 = geometry.Edge(m, None, vert.end)
        idx = c.edges.index(vert)
        c.edges[idx:idx + 1] = [e1, e2]
        vert.start.outgoing = e1
        m.incoming = e1
        m.outgoing = e2
        vert.end.incoming = e2
        dx = min(max(params.serif_tip_em * em,
                     params.serif_tip_ratio * e_v), 1.5 * e_v)
        for nd in nodes:
            nd.pos = nd.pos + np.array([dx, 0.0])
        for e in edges:
            if e.ctrl is not None:
                e.ctrl = e.ctrl + np.array([dx, 0.0])
        _rebuild_nodes(c)
        made += 1
    return made
