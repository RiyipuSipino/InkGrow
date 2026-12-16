"""Vertical-local grey: one robust statistic per vertical edge.

The value uses only the samples of that vertical edge (no horizontal bands,
no horizontal count).  This removes the crossing spikes without letting the
horizontal layout decide the vertical's grey.
"""
from __future__ import annotations

from collections import defaultdict


def apply_vertical_gray(samples, params):
    groups = defaultdict(list)
    for s in samples:
        if s._edge is not None:
            groups[id(s._edge)].append(s)
    n = 0
    for edge_id, ss in groups.items():
        e = ss[0]._edge
        if e is None or len(ss) < 3:
            continue
        t = e.tangent(0.5)
        if abs(t[0]) > 0.3:
            continue
        vals = sorted(s.gray for s in ss)
        q = min(max(params.vertical_gray_q, 0.0), 1.0)
        v = vals[int(round(q * (len(vals) - 1)))]
        for s in ss:
            s.gray = v
            n += 1
    return n
