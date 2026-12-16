"""Structural stem-pair detector: 林/麻 have two close parallel thick stems.

No character names are involved.  Two vertical sides are paired into a stem
by their x separation; two stems are a "pair" when their centres are
0.08–0.17 em apart and their y-ranges overlap.  The boost is applied only to
the sides of such stems.
"""
from __future__ import annotations

import numpy as np


def _vertical_edges(contours, params):
    out = []
    for c in contours:
        for e in c.edges:
            t = e.tangent(0.5)
            if abs(t[0]) > 0.2 or e.length() < 0.10 * params.upem:
                continue
            ink = (float(np.mean([s.ink for s in e.samples]))
                   if e.samples else 0.0)
            if ink <= params.k:
                continue
            ys = [s.pos[1] for s in e.samples]
            if not ys:
                continue
            x = float(np.mean([s.pos[0] for s in e.samples]))
            out.append((x, min(ys), max(ys), ink, e))
    out.sort(key=lambda z: z[0])
    return out


def _stems(edges, em):
    used = set()
    stems = []
    for i, e in enumerate(edges):
        if i in used:
            continue
        best = None
        for j in range(i + 1, len(edges)):
            if j in used:
                continue
            f = edges[j]
            dx = f[0] - e[0]
            if dx > 0.09 * em:
                break
            if dx < 0.03 * em:
                continue
            ov = min(e[2], f[2]) - max(e[1], f[1])
            if ov <= 0.4 * min(e[2] - e[1], f[2] - f[1]):
                continue
            score = abs(dx - 0.055 * em)
            if best is None or score < best[0]:
                best = (score, j)
        if best is None:
            continue
        j = best[1]
        f = edges[j]
        used.add(i)
        used.add(j)
        stems.append({
            'x0': min(e[0], f[0]), 'x1': max(e[0], f[0]),
            'cx': 0.5 * (e[0] + f[0]),
            'y0': max(e[1], f[1]), 'y1': min(e[2], f[2]),
            'edges': [e[4], f[4]],
            'ink': max(e[3], f[3]),
        })
    return stems


def find_stem_pairs(contours, params, em):
    stems = _stems(_vertical_edges(contours, params), em)
    pairs = []
    for i in range(len(stems)):
        for j in range(i + 1, len(stems)):
            a, b = stems[i], stems[j]
            dx = abs(a['cx'] - b['cx'])
            if not (0.08 * em <= dx <= 0.14 * em):
                continue
            ov = min(a['y1'], b['y1']) - max(a['y0'], b['y0'])
            if ov <= 0.45 * max(a['y1'] - a['y0'], b['y1'] - b['y0']):
                continue
            pairs.append((a, b))
    return pairs


def apply_stem_pair_boost(contours, params, em):
    pairs = find_stem_pairs(contours, params, em)
    n = 0
    for a, b in pairs:
        for st in (a, b):
            for e in st['edges']:
                for s in e.samples:
                    s.gray = max(s.gray, params.stem_pair_gray)
                    s.force_gray = True
                    n += 1
    return n
