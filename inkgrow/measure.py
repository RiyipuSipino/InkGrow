"""Local ink measurement and the amount of outward growth.

For every outline edge we take a few samples.  At each sample the local ink
amount is the radius of the largest inscribed disc that is tangent to the
outline there (the "medial ball" radius), measured by walking inward along
the normal and looking for the point where the distance-to-ink stops growing.
This is the thickness the pen actually has at that edge; unlike a ray through
the whole glyph it does not run away along stroke ends, and unlike a plain
distance field it is not fooled by junctions.
"""

from __future__ import annotations

import numpy as np

from .raster import GlyphRaster


def smoothstep(lo, hi, x):
    if hi <= lo:
        return 1.0 if x >= hi else 0.0
    t = np.clip((x - lo) / (hi - lo), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def sample_edges(contours, raster: GlyphRaster, em=2048.0,
                 samples_per_edge=5, min_edge=10.0, max_t_em=0.48):
    """Attach Sample objects (position, normal) to every edge."""
    all_samples = []
    for c in contours:
        for e in c.edges:
            L = e.length()
            e.samples = []
            if L < min_edge:
                continue
            t0 = min(0.3, max(0.04, 30.0 / L))
            n = int(np.clip(np.ceil(L / 300.0) + 2, 2, samples_per_edge))
            n = max(n, 2)
            ts = np.linspace(t0, 1.0 - t0, n)
            if L < 70.0:
                ts = np.array([0.5])
            for t in ts:
                p = e.point(t)
                tg = e.tangent(t)
                nrm = c.outward(tg)
                s = _Sample(t=t, pos=p, normal=nrm)
                s._edge = e
                e.samples.append(s)
                all_samples.append(s)
    return all_samples


class _Sample:
    __slots__ = ("t", "pos", "normal", "half_width", "ink", "gray",
                 "clearance", "raw_off", "off", "chord", "density", "outer",
                 "frame", "force_gray", "_edge")

    def __init__(self, t, pos, normal):
        self.t = t
        self.pos = pos
        self.normal = normal
        self.half_width = 0.0
        self.ink = 0.0
        self.gray = 0.5
        self.clearance = 1e9
        self.raw_off = 0.0
        self.off = 0.0
        self.chord = 0.0
        self.density = 0.0
        self.outer = False
        self.frame = False
        self.force_gray = False
        self._edge = None


def probe_half_widths(samples, raster: GlyphRaster, max_t_em=0.48, em=2048.0,
                      tol_px=1.2):
    """Vectorised medial-ball probe along the inward normal."""
    if not samples:
        return
    pts = np.array([s.pos for s in samples], dtype=np.float64)
    nrm = np.array([s.normal for s in samples], dtype=np.float64)

    step = raster.scale
    tmax = max_t_em * em
    tgrid = np.arange(0.0, tmax + step, step)
    q = pts[:, None, :] - nrm[:, None, :] * tgrid[None, :, None]
    din = raster.sample(raster.din, q)          # S x T

    ok = din >= (tgrid[None, :] - tol_px * raster.scale)
    rev = ok[:, ::-1]
    last = rev.argmax(axis=1)
    has = rev.any(axis=1)
    idx = np.where(has, len(tgrid) - 1 - last, -1)

    n_s = len(samples)
    hw = np.zeros(n_s)
    valid = idx >= 0
    if valid.any():
        jj = np.clip(idx, 0, len(tgrid) - 2)
        rows = np.arange(n_s)
        f0 = din[rows, jj] - tgrid[jj]
        f1 = din[rows, jj + 1] - tgrid[jj + 1]
        den = f1 - f0
        good = np.abs(den) > 1e-9
        frac = np.where(good, f0 / np.where(good, den, 1.0), 0.0)
        t = tgrid[jj] + frac * (tgrid[jj + 1] - tgrid[jj])
        t = np.clip(t, tgrid[jj], tgrid[jj + 1])
        t[idx == len(tgrid) - 1] = tgrid[-1]
        hw = np.where(valid, np.maximum(t - tol_px * raster.scale, 0.0), 0.0)
    for s, h in zip(samples, hw):
        s.half_width = float(max(h, 0.0))
        s.ink = float(min(2.0 * h, em))


def probe_chord(samples, raster: GlyphRaster, em=2048.0, max_t_em=0.36):
    """Ink thickness just across the outline, measured along the inward normal.

    This is the perpendicular chord through the local stroke.  It is long
    along a stroke end (where the normal points down the stroke) and short
    across a serif, so it is combined with the medial-ball radius below.
    """
    if not samples:
        return
    pts = np.array([s.pos for s in samples], dtype=np.float64)
    nrm = np.array([s.normal for s in samples], dtype=np.float64)
    step = max(raster.scale, 2.0)
    tmax = max_t_em * em
    tgrid = np.arange(step, tmax + step, step)
    q = pts[:, None, :] - nrm[:, None, :] * tgrid[None, :, None]
    din = raster.sample(raster.din, q)
    inside = din > 0.35 * raster.scale

    S, T = inside.shape
    start = inside.argmax(axis=1)
    has_start = inside.any(axis=1)
    ar = np.arange(T, dtype=np.int64)[None, :]
    after = (~inside) & (ar > start[:, None])
    has_exit = after.any(axis=1)
    j = after.argmax(axis=1)
    chord = np.where(has_exit, tgrid[j] - 0.5 * step, tmax)
    chord = np.where(has_start, chord, 0.0)
    for s, c in zip(samples, chord):
        s.chord = float(max(c, 0.0))
        # Perpendicular thickness: the smaller of the chord and the ball
        # diameter.  A serif is thick in the ball sense but thin across its
        # own edge; a stroke end is long along the chord but thin in the ball
        # sense.  Taking the minimum keeps both honest.
        ink = min(s.chord, 2.0 * s.half_width)
        s.ink = float(min(ink, em))
        s.half_width = 0.5 * s.ink


def probe_gray(samples, raster: GlyphRaster, em=2048.0, offset_em=0.004):
    if not samples:
        return
    pts = np.array([s.pos for s in samples], dtype=np.float64)
    nrm = np.array([s.normal for s in samples], dtype=np.float64)
    # Slightly inside the outline: the blurred coverage at a straight edge is
    # ~0.5, at a convex serif <0.5 and at a concave junction >0.5.  The depth
    # must be small relative to the thinnest stroke (see gray_sample_em).
    q = pts - nrm * (offset_em * em)
    g = raster.sample(raster.gray, q)
    for s, v in zip(samples, g):
        s.gray = float(np.clip(v, 0.0, 1.0))


def probe_density(samples, raster: GlyphRaster, sigma_em=0.06):
    """Coarse local ink density, used for structural component control."""
    if not samples:
        return
    from scipy.ndimage import gaussian_filter, zoom
    # 128 ppem is plenty for a 0.06 em blur and is much cheaper than 512.
    f = max(1, int(round(raster.ppem / 128.0)))
    small = zoom(raster.alpha.astype(np.float64), 1.0 / f, order=1)
    d = gaussian_filter(small, max(sigma_em * raster.ppem / f, 1.0),
                        mode='constant')
    big = zoom(d, f, order=1, grid_mode=True, mode='nearest')
    full = np.zeros_like(raster.alpha, dtype=np.float64)
    hh = min(full.shape[0], big.shape[0])
    ww = min(full.shape[1], big.shape[1])
    full[:hh, :ww] = big[:hh, :ww]
    pts = np.array([s.pos for s in samples], dtype=np.float64)
    vals = raster.sample(full, pts)
    for s, v in zip(samples, vals):
        s.density = float(np.clip(v, 0.0, 1.0))


def probe_clearance(samples, raster: GlyphRaster, max_t_em=0.10, em=2048.0):
    """Distance across the empty gap on the outward side of a sample."""
    if not samples:
        return
    pts = np.array([s.pos for s in samples], dtype=np.float64)
    nrm = np.array([s.normal for s in samples], dtype=np.float64)
    step = max(raster.scale, 2.0)
    tmax = max_t_em * em
    tgrid = np.arange(step, tmax + step, step)
    q = pts[:, None, :] + nrm[:, None, :] * tgrid[None, :, None]
    dout = raster.sample(raster.dout, q)
    gap = 2.0 * np.max(dout, axis=1)
    for s, g in zip(samples, gap):
        s.clearance = float(max(g, 2.0 * step))


def compute_offsets(contours, params, em=2048.0):
    """raw_off -> off for every sample, then distribute to edge ends."""
    k = params.k
    for c in contours:
        for e in c.edges:
            for s in e.samples:
                w = s.ink
                is_horizontal = (params.hei_mode
                                 and abs(float(s.normal[1])) > 0.7)
                if params.hei_mode and params.hei_uniform_em > 0.0:
                    # Hei: standard FreeType FT_Outline_Embolden-style
                    # uniform normal displacement.  No width gate, no
                    # "thicker grows more"; grey is applied below.
                    base = params.hei_uniform_em * em
                    if params.hei_target_em > 0.0:
                        # Minimum Hei weight: thin strokes are lifted to
                        # the target; thicker strokes keep the uniform push.
                        need = 0.5 * (params.hei_target_em * em - w)
                        base = max(base, need)
                else:
                    k_use = (params.hei_h_k
                             if is_horizontal and params.hei_h_k > 0.0
                             else k)
                    if w <= k_use:
                        base = 0.0
                    else:
                        x = w - k_use
                        if params.gate_soft_em > 0.0:
                            band = params.gate_soft_em * em
                            t = min(1.0, x / max(band, 1.0))
                            x *= smoothstep(0.0, 1.0, t)
                        base = params.strength * 0.5 * x
                        if (params.hei_mode and params.hei_power > 1.0
                                and w > 0.0):
                            ref = max(1.0, params.hei_ref_em * em)
                            base *= (w / ref) ** (params.hei_power - 1.0)
                base = min(base, params.max_offset)
                if is_horizontal and params.hei_h_strength != 1.0:
                    base = min(params.max_offset,
                               base * params.hei_h_strength)
                if params.horizontal_gate:
                    # direction gate: |n_x| = 0 on a horizontal edge,
                    # 1 on a vertical edge.  Keep 橫 at the original width.
                    hfac = smoothstep(params.horizontal_gate_lo,
                                      params.horizontal_gate_hi,
                                      abs(float(s.normal[0])))
                    base *= hfac
                # In Hei mode a horizontal edge is checked with its own
                # brake: its weight is structural, so it must not be skipped
                # by the vertical width gate.
                if is_horizontal:
                    gp = params.gray_h_protect
                    glo = params.gray_h_lo
                    ghi = params.gray_h_hi
                    if params.gray_h_max_ink > 0.0:
                        gray_on = (s.ink <= params.gray_h_max_ink * params.k
                                   or s.force_gray)
                    else:
                        gray_on = True
                else:
                    gp = params.gray_protect
                    glo = params.gray_lo
                    ghi = params.gray_hi
                    if params.gray_max_ink > 0.0:
                        gray_on = (s.ink <= params.gray_max_ink * params.k
                                   or s.force_gray)
                    else:
                        gray_on = True
                if gray_on:
                    gfac = 1.0 - gp * smoothstep(glo, ghi, s.gray)
                    gfac = max(params.gray_floor, gfac)
                    base *= max(0.0, gfac)
                if params.density_protect > 0.0:
                    dfac = 1.0 - params.density_protect * smoothstep(
                        params.density_lo, params.density_hi, s.density)
                    base *= max(0.0, dfac)
                if (s.clearance < 1e8
                        and s.gray < params.clearance_gray_skip):
                    base = min(base, params.clearance_ratio * s.clearance)
                fac = (params.inner_bold if c.hole else params.outer_bold)
                base *= fac
                s.raw_off = max(0.0, min(base, params.max_offset))
            _smooth_edge_offsets(e, params, em)
            if e.samples:
                e.off0 = e.samples[0].off
                e.off1 = e.samples[-1].off
            else:
                e.off0 = e.off1 = 0.0

    # At a corner the medial-ball radius is polluted by the neighbouring
    # stroke: the last half-width of a side is limited by the cap that cuts
    # it.  A side that is cut by another stroke must nevertheless keep the
    # thickness measured away from that cut, otherwise the whole stem would
    # taper towards every junction.  So for corner ends we extrapolate from
    # samples outside a margin; smooth ends keep their local value (this is
    # what preserves the taper of a 撇 / 捺 tip).
    for c in contours:
        for e in c.edges:
            e.off0 = _end_offset(e, e.start, params, em, True)
            e.off1 = _end_offset(e, e.end, params, em, False)
    for c in contours:
        for n in c.nodes:
            if (not n.corner and n.incoming is not None
                    and n.outgoing is not None):
                v = 0.5 * (n.incoming.off1 + n.outgoing.off0)
                n.incoming.off1 = v
                n.outgoing.off0 = v


def propagate_short_arm_offsets(contours, params, em=2048.0):
    """Carry a neighbour's offset into a short horizontal arm.

    The hard ink gate leaves a thin arm at zero while its serif/vertical is
    boldened, producing a visible weight step.  On short horizontal edges we
    take the larger offset of the adjacent edges at each end, so the arm
    ramps into the terminal instead of stopping at the gate.
    """
    if not params.arm_bold:
        return
    lim = params.arm_len_ref_em * em
    for c in contours:
        for e in c.edges:
            t = e.tangent(0.5)
            if abs(t[1]) > 0.2 or e.length() > lim:
                continue
            for at_start in (True, False):
                node = e.start if at_start else e.end
                nbs = []
                for nb in (node.incoming, node.outgoing):
                    if nb is None or nb is e:
                        continue
                    tn = nb.tangent(0.5)
                    # only a sloped serif may lend its offset; a vertical or
                    # another horizontal must not bolden the whole arm.
                    if abs(tn[0]) < 0.3 or abs(tn[1]) < 0.2:
                        continue
                    nbs.append(nb.off1 if nb.end is node else nb.off0)
                if not nbs:
                    continue
                v = max(nbs)
                if at_start:
                    e.off0 = max(e.off0, v)
                else:
                    e.off1 = max(e.off1, v)


def _end_offset(edge, node, params, em, at_start):
    if not edge.samples:
        return 0.0
    offs = [s.off for s in edge.samples]
    if not node.corner:
        return offs[0] if at_start else offs[-1]
    if params.corner_end_max:
        t1 = edge.tangent_end() if edge.end is node else edge.tangent_start()
        other = node.outgoing if edge is node.incoming else node.incoming
        if other is not None:
            t2 = other.tangent_start() if other.start is node else other.tangent_end()
            hv = ((abs(t1[0]) < 0.2 and abs(t2[1]) < 0.2)
                  or (abs(t2[0]) < 0.2 and abs(t1[1]) < 0.2))
            # top 横折: either vertical-up incoming + horizontal outgoing, or
            # horizontal incoming + vertical-down outgoing.  The bottom hook
            # has vertical-down incoming and is excluded.
            fold = ((abs(t1[0]) < 0.2 and abs(t2[1]) < 0.2 and t1[1] > 0.0)
                    or (abs(t1[1]) < 0.2 and abs(t2[0]) < 0.2 and t2[1] < 0.0))
            if hv and fold:
                return float(max(offs))
    L = edge.length()
    margin = params.end_margin_em * em
    keep = []
    for i, s in enumerate(edge.samples):
        d = s.t * L if at_start else (1.0 - s.t) * L
        if d >= margin:
            keep.append(i)
    if len(keep) >= 2:
        t = np.array([edge.samples[i].t for i in keep])
        v = np.array([edge.samples[i].off for i in keep])
        n = len(t)
        st = t.sum()
        stt = (t * t).sum()
        sv = v.sum()
        stv = (t * v).sum()
        den = n * stt - st * st
        if abs(den) < 1e-12:
            return float(np.max(offs))
        slope = (n * stv - st * sv) / den
        inter = (sv - slope * st) / n
        target = 0.0 if at_start else 1.0
        val = slope * target + inter
        return float(np.clip(val, 0.0, max(offs) * 1.15))
    if keep:
        return float(offs[keep[0]])
    return float(max(offs))


def apply_continuity(contours, params, em=2048.0):
    """Unify the offset along collinear side segments cut apart by crossings.

    A vertical side is often split into several edges by the horizontals it
    meets.  Each segment is measured separately, so the end effects at every
    cut can make the side step in and out.  Segments that are collinear,
    share the same outward direction and are separated by at most
    ``continuity_gap_em`` are chained; each endpoint is blended toward the
    chain's median offset.  A small end-to-end taper on a single long line
    edge is flattened as well.
    """
    if params.continuity <= 0:
        return
    thr = float(np.sin(np.deg2rad(params.continuity_angle_deg)))
    items = []
    for c in contours:
        for e in c.edges:
            if e.ctrl is not None:
                continue
            p0, p1 = e.start.pos, e.end.pos
            d = p1 - p0
            L = float(np.hypot(*d))
            if L < 1e-6:
                continue
            t = d / L
            n = c.outward(t)
            if abs(t[0]) <= thr and abs(t[1]) >= 0.9:
                axis = "v"
                pos = 0.5 * (p0[0] + p1[0])
                lo, hi = sorted((p0[1], p1[1]))
                sign = 1 if n[0] > 0 else -1
            elif abs(t[1]) <= thr and abs(t[0]) >= 0.9:
                axis = "h"
                pos = 0.5 * (p0[1] + p1[1])
                lo, hi = sorted((p0[0], p1[0]))
                sign = 1 if n[1] > 0 else -1
            else:
                continue
            items.append([axis, sign, pos, lo, hi, L, e])

    groups = {}
    for it in items:
        groups.setdefault((it[0], it[1]), []).append(it)

    gap = params.continuity_gap_em * em
    for arr in groups.values():
        arr.sort(key=lambda z: z[2])
        pos_clusters = []
        for it in arr:
            if pos_clusters and abs(it[2] - pos_clusters[-1][-1][2]) <= params.continuity_pos_tol:
                pos_clusters[-1].append(it)
            else:
                pos_clusters.append([it])
        for pc in pos_clusters:
            pc.sort(key=lambda z: z[3])
            chains = [[pc[0]]]
            for it in pc[1:]:
                if it[3] - chains[-1][-1][4] <= gap:
                    chains[-1].append(it)
                else:
                    chains.append([it])
            for ch in chains:
                if len(ch) >= 2:
                    vals = np.array([max(it[6].off0, it[6].off1) for it in ch])
                    target = float(np.median(vals))
                    for it in ch:
                        e = it[6]
                        e.off0 += params.continuity * (target - e.off0)
                        e.off1 += params.continuity * (target - e.off1)
                elif ch[0][5] > 0.05 * em:
                    e = ch[0][6]
                    if abs(e.off0 - e.off1) > 2.0:
                        m = 0.5 * (e.off0 + e.off1)
                        w = 0.35 * params.continuity
                        e.off0 += w * (m - e.off0)
                        e.off1 += w * (m - e.off1)


def _smooth_edge_offsets(edge, params, em=2048.0):
    vals = [s.raw_off for s in edge.samples]
    if not vals:
        return
    if len(vals) < 3 or params.smooth_em <= 0:
        for s in edge.samples:
            s.off = s.raw_off
        return
    # Gaussian smoothing in arc length within this edge.
    pos = [s.pos for s in edge.samples]
    d = [0.0]
    for i in range(1, len(pos)):
        d.append(d[-1] + float(np.hypot(*(pos[i] - pos[i - 1]))))
    d = np.array(d)
    sigma = params.smooth_em * em
    out = np.zeros(len(vals))
    for i in range(len(vals)):
        w = np.exp(-0.5 * ((d - d[i]) / sigma) ** 2)
        out[i] = float(np.dot(vals, w) / w.sum())
    for s, v in zip(edge.samples, out):
        s.off = v

def propagate_hei_terminals(contours, params, em=2048.0):
    """Carry the body offset through a node (Hei mode only).

    A tapered falling stroke or a short lower arm has a pointed end whose
    local ink is below k, so compute_offsets leaves it at zero.  In a Hei face
    a terminal must be as heavy as the body.  For every node, take a robust
    interior offset of the two incident edges and lift both incident end
    offsets to it.  This is a local node correction; it does not change the
    ink threshold or the clearance cap.
    """
    if not params.hei_mode or params.hei_terminal_bold <= 0.0:
        return 0
    ratio = params.hei_terminal_bold
    changed = 0
    for c in contours:
        for node in c.nodes:
            es = [e for e in (node.incoming, node.outgoing) if e is not None]
            vals = [s.off for e in es for s in e.samples]
            if len(vals) < 2:
                continue
            target = float(np.percentile(vals, 75)) * ratio
            if target <= 0.0:
                continue
            for e in es:
                if e.end is node:
                    if e.off1 < target:
                        e.off1 = target
                        changed += 1
                if e.start is node:
                    if e.off0 < target:
                        e.off0 = target
                        changed += 1
    return changed
