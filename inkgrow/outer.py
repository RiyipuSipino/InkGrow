"""Outer-frame boost by white-region topology.

Exterior white = white component touching the bitmap border.  A frame side is
an edge whose outward probe is exterior white AND whose inward probe (through
the stroke) is an enclosed hole.  That excludes ordinary outer strokes and
inner strokes that face the exterior.
"""
from __future__ import annotations

import numpy as np


def probe_outer(samples, raster, em, probe_em=0.02, contours=None):
    from scipy.ndimage import label
    white = ~raster.mask.astype(bool)
    lab, n = label(white)
    if n == 0:
        for s in samples:
            s.outer = False
            s.frame = False
        return
    outer_edges = set()
    if contours:
        boxes = []
        for c in contours:
            xs = [s.pos[0] for e in c.edges for s in e.samples]
            ys = [s.pos[1] for e in c.edges for s in e.samples]
            if xs:
                boxes.append(((min(xs), min(ys), max(xs), max(ys)), c))
        for i, (b, c) in enumerate(boxes):
            x0, y0, x1, y1 = b
            for j, (d, _) in enumerate(boxes):
                if i == j:
                    continue
                if x0 - 1 <= d[0] and d[2] <= x1 + 1 and \
                        y0 - 1 <= d[1] and d[3] <= y1 + 1:
                    outer_edges.update(id(e) for e in c.edges)
                    break
    border = np.concatenate([lab[0, :], lab[-1, :], lab[:, 0], lab[:, -1]])
    border = border[border > 0]
    ext = int(np.bincount(border).argmax()) if len(border) else 0
    p = probe_em * em
    out_pts = np.array([s.pos + s.normal * p for s in samples])
    in_pts = np.array([s.pos - s.normal * (s.ink + p) for s in samples])
    out = np.rint(raster.sample(lab.astype(np.float64), out_pts)).astype(int)
    ins = np.rint(raster.sample(lab.astype(np.float64), in_pts)).astype(int)
    ofx, ofy = raster._to_frac(out_pts)
    ifx, ify = raster._to_frac(in_pts)
    h, w = lab.shape
    out_in = (ofx >= 0) & (ofx < w) & (ofy >= 0) & (ofy < h)
    in_in = (ifx >= 0) & (ifx < w) & (ify >= 0) & (ify < h)
    for s, o, i, oi, ii in zip(samples, out, ins, out_in, in_in):
        s.outer = bool((not oi) or (o == ext and ext > 0))
        s.frame = bool(s.outer and ii and i > 0 and i != ext)
        if s.frame and outer_edges is not None:
            if s._edge is None or id(s._edge) not in outer_edges:
                s.frame = False


def apply_outer_extra(samples, params):
    n = 0
    seen = set()
    for s in samples:
        if s.frame:
            base = params.outer_extra
            if params.outer_ratio > 0.0:
                width = 2.0 * s.half_width if s.half_width > 0 else s.ink
                base = min(max(params.outer_ratio * width, params.outer_min),
                           params.outer_max)
            ratio = 1.0
            if s._edge is not None:
                t = s._edge.tangent(0.5)
                if abs(t[1]) <= 0.2:
                    ratio = params.outer_h_ratio
            extra = base * ratio
            if extra <= 0.0:
                continue
            s.off = min(params.max_offset, s.off + extra)
            if s._edge is not None and id(s._edge) not in seen:
                seen.add(id(s._edge))
                s._edge.off0 = min(params.max_offset, s._edge.off0 + extra)
                s._edge.off1 = min(params.max_offset, s._edge.off1 + extra)
            n += 1
    return n
