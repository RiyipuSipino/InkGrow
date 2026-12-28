"""Per-glyph auto-bold pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field, asdict, replace

import numpy as np
import pathops
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib.tables import ttProgram

from . import geometry
from .measure import (apply_continuity, compute_offsets,
                      propagate_hei_terminals,
                      propagate_short_arm_offsets, probe_chord,
                      probe_clearance, probe_gray,
                      probe_half_widths, sample_edges)
from .outer import apply_outer_extra, probe_outer
from .raster import make_raster
from .seriftip import apply_serif_tips, find_serif_tips
from .stempair import apply_stem_pair_boost
from .vgray import apply_vertical_gray


@dataclass
class BoldParams:
    # ink threshold: strokes with ink amount (perpendicular thickness) <= k
    # are left exactly as they are.
    k: float = 65.0
    # growth factor: e = strength * (half_width - k/2)
    strength: float = 0.55
    # hard cap of the outward growth per side, in font units
    max_offset: float = 50.0
    outer_bold: float = 1.0
    inner_bold: float = 1.0
    entry_flare_em: float = 0.0
    entry_flare_band_em: float = 0.03
    segment_extra: float = 0.0
    segment_max_len_em: float = 0.12
    maru_pie_extra: float = 0.0
    # soften the ink<=k cutoff over this band (em); 0 keeps the hard gate.
    gate_soft_em: float = 0.0
    # carry the neighbour offset into short horizontal arms (serif terminals).
    arm_bold: bool = False
    arm_len_ref_em: float = 0.25
    corner_end_max: bool = False
    fold_tip_shift_em: float = 0.0
    fold_tip_radius_em: float = 0.15
    latin_terminal_taper: bool = False
    latin_terminal_band_em: float = 0.05
    latin_terminal_y_band_em: float = 0.10
    # local grey control: reduce growth where the outline sits in a concave
    # junction or a narrow counter (blurred coverage at the boundary rises
    # above the 0.5 of a straight edge).
    gray_protect: float = 0.45
    gray_floor: float = 0.0
    gray_lo: float = 0.58
    gray_hi: float = 0.85
    # how far inside the outline the grey probe is taken (em).  0.004 em is
    # 8 font units; on a 52-unit horizontal that is already 15% of the half
    # width, so the probe reads >0.5 on straight thin strokes too.
    gray_sample_em: float = 0.004
    # Hei/Sans mode: horizontal strokes are structural, not hairlines.
    # They get the same frame extra as verticals and their own grey check.
    hei_mode: bool = False
    preclean: bool = False
    postclean: bool = True
    hei_uniform_em: float = 0.0
    hei_target_em: float = 0.0
    hei_h_strength: float = 1.0
    hei_h_k: float = 0.0
    hei_power: float = 1.0
    hei_ref_em: float = 0.05
    hei_terminal_bold: float = 0.0
    gray_h_protect: float = 0.75
    gray_h_lo: float = 0.52
    gray_h_hi: float = 0.60
    # 0 = no width gate: every horizontal edge is grey-checked independently.
    gray_h_max_ink: float = 0.0
    # Heavy-only: on a thick vertical, ignore the grey coming from thin
    # horizontal bands (crossings/T-junctions) so the stem is not thinned.
    gray_hband_mask: bool = False
    gray_hband_margin_em: float = 0.012
    gray_hband_max_off: float = 4.0
    gray_hband_min_len_em: float = 0.02
    # Heavy-only: allow the central vertical of 田/甲/曲/東 to be non-uniform:
    # thin inside the enclosure, keep the 出头 part at full width.
    middle_stem_policy: bool = False
    middle_stem_gray: float = 0.54
    middle_stem_margin_em: float = 0.015
    # Heavy-only: extra grey on the thick verticals of the 麻 component.
    ma_gray_boost: float = 0.0
    # Structural replacement for the 麻 character list: boost close parallel
    # thick stems (林/麻-like).  No glyph names involved.
    stem_pair_boost: bool = False
    stem_pair_gray: float = 0.58
    # Legacy: exempt the simple enclosure glyph list from grey control.
    simple_no_gray: bool = True
    # Structural coarse-density control (no glyph names).
    density_protect: float = 0.0
    density_lo: float = 0.39
    density_hi: float = 0.45
    density_sigma_em: float = 0.06
    # Only thin strokes take grey suppression; thick stems are protected
    # unless a component rule forces grey >= gray_force.
    gray_max_ink: float = 0.0
    gray_force: float = 0.58
    vertical_gray_q: float = 0.0
    # Latin can use a smaller strength/cap than CJK (0 = same as global).
    latin_strength: float = 0.0
    latin_max_offset: float = 0.0
    latin_k: float = 0.0
    glyph_scale: float = 1.0
    # Flat enclosure frame (四/罒/皿): extra offset on the outer frame edges.
    frame_extra: float = 0.0
    frame_min_aspect: float = 1.3
    frame_max_h_em: float = 0.33
    frame_min_w_em: float = 0.35
    # General frame: extra on exterior-facing sides of enclosed shapes.
    outer_extra: float = 0.0
    outer_ratio: float = 0.0
    outer_min: float = 0.0
    outer_max: float = 50.0
    outer_h_ratio: float = 0.0
    outer_probe_em: float = 0.02
    inner_extra: float = 0.0
    diag_extra: float = 0.0
    diag_len_ref_em: float = 0.55
    # Conservative thick-root classifier: only major diagonal roots whose
    # thickness, two incident slopes and shave amount all qualify.
    root_preserve: bool = False
    # 撇 roots are thickened by pushing the root node outward; 捺 is untouched.
    pie_root_boost_em: float = 0.040
    pie_root_min_ink: float = 0.85
    pie_root_min_angle_deg: float = 30.0
    pie_root_max_angle_deg: float = 80.0
    pie_root_diag_min_deg: float = 20.0
    pie_root_diag_max_deg: float = 80.0
    pie_root_min_len_em: float = 0.20
    pie_root_other_len_em: float = 0.14
    pie_root_pair_em: float = 0.20
    na_extra: float = 0.0
    diag_tip_taper: bool = False
    diag_tip_min_len_em: float = 0.25
    bbox_extra: float = 0.0
    # Heavy-only direction gate: 1 on verticals/diagonals, 0 on horizontals.
    # Off by default; the Extreme NoH experiment turns it on.
    horizontal_gate: bool = False
    horizontal_gate_lo: float = 0.20
    horizontal_gate_hi: float = 0.45
    # keep at least this share of a narrow gap (fraction of gap width)
    clearance_ratio: float = 0.30
    clearance_gray_skip: float = 1.0
    # smoothing of the offset along an edge, in em
    smooth_em: float = 0.018
    # at a corner, ignore samples this close to the cut when extrapolating
    end_margin_em: float = 0.04
    # align the upper/lower segments of a vertical stem after offsetting
    vertical_align: bool = False
    # continuity of collinear vertical/horizontal sides that were cut apart
    # by crossing strokes: blend each segment's offset toward the chain's
    # robust target.  0 disables the pass.
    continuity: float = 0.55
    continuity_gap_em: float = 0.12
    continuity_pos_tol: float = 8.0
    continuity_angle_deg: float = 6.0
    # Heavy-only: move the right tip of a 橫折 serif to the right so the
    # triangle is not swallowed by the right vertical.  Length/amount in em.
    serif_tip_em: float = 0.01
    turn_tip_em: float = 0.012
    center_shift_ratio: float = 0.0
    vertical_uniform: bool = False
    serif_tip_min_off: float = 5.0
    serif_tip_normal_x: float = 0.4
    # the tip also follows the vertical's growth, so ExtremeHeavy keeps the
    # triangle; Heavy (e≈25) still uses the 0.01 em floor.
    serif_tip_ratio: float = 0.5
    # A true 橫折 serif is a short triangular group.  A long group is a
    # diagonal-stroke junction (e.g. 农/衣 撇腹), not a serif tip.
    serif_tip_max_group_em: float = 0.06
    serif_tip_taper: bool = False
    # measurement raster
    ppem: int = 512
    ss: int = 1
    upem: float = 2048.0
    # number of times to retry with a smaller offset when a counter closes
    max_retries: int = 2
    retry_scale: float = 0.72
    # safety
    max_offset_em: float = 0.030


@dataclass
class GlyphResult:
    name: str
    glyph: object
    changed: bool
    attempts: int
    max_offset: float = 0.0
    mean_offset: float = 0.0
    holes_before: int = 0
    holes_after: int = 0
    nodes: int = 0
    area_before: float = 0.0
    area_after: float = 0.0
    error: str = ""
    debug: dict = field(default_factory=dict)


def glyph_from_path(path):
    pen = TTGlyphPen(None)
    path.draw(pen)
    g = pen.glyph()
    if g.numberOfContours > 0 and hasattr(g, "coordinates"):
        xs = [p[0] for p in g.coordinates]
        ys = [p[1] for p in g.coordinates]
        g.xMin, g.yMin, g.xMax, g.yMax = min(xs), min(ys), max(xs), max(ys)
    else:
        g.xMin = g.yMin = g.xMax = g.yMax = 0
    g.program = ttProgram.Program()
    g.program.fromBytecode(b"")
    return g


def _path_area(path):
    return abs(path.area)


def _has_diagonal_fold(contours):
    """True when a diagonal edge ends in a horizontal/vertical 撇折."""
    for c in contours:
        for e in c.edges:
            t = e.tangent(0.5)
            dx, dy = float(t[0]), float(t[1])
            if dy > 0.0:
                dx, dy = -dx, -dy
            if dx >= 0.0 or abs(dx) <= 0.3 or abs(dy) <= 0.3:
                continue
            tip = e.end if e.end.pos[1] < e.start.pos[1] else e.start
            other = (tip.incoming if tip.outgoing is e else tip.outgoing)
            if other is None:
                continue
            tt = (other.tangent_start() if other.start is tip
                  else other.tangent_end())
            if abs(tt[0]) < 0.2 or abs(tt[1]) < 0.2:
                return True
    return False


def _shift_fold_tips(contours, params, em):
    """Extend the small triangle at a top 横折 corner to the right."""
    dx = params.fold_tip_shift_em * em
    rad = params.fold_tip_radius_em * em
    for c in contours:
        for n in c.nodes:
            if not n.corner or n.incoming is None or n.outgoing is None:
                continue
            ti = n.incoming.tangent_end()
            to = n.outgoing.tangent_start()
            fold = ((abs(ti[0]) < 0.2 and abs(to[1]) < 0.2 and ti[1] > 0.0)
                    or (abs(ti[1]) < 0.2 and abs(to[0]) < 0.2 and to[1] < 0.0))
            if not fold:
                continue
            cx, cy = n.pos
            for m in c.nodes:
                if m.pos[0] <= cx or m.pos[1] <= cy:
                    continue
                if (m.pos[0] - cx) ** 2 + (m.pos[1] - cy) ** 2 > rad * rad:
                    continue
                m.pos = (m.pos[0] + dx, m.pos[1])


def _taper_latin_terminals(contours, params, em):
    """Keep B/D/E left serif tips from flaring upward."""
    pts = [n.pos for c in contours for n in c.nodes]
    if not pts:
        return
    xmin = min(p[0] for p in pts)
    ymin = min(p[1] for p in pts)
    ymax = max(p[1] for p in pts)
    lim = xmin + params.latin_terminal_band_em * em
    ylim = params.latin_terminal_y_band_em * em
    for c in contours:
        for n in c.nodes:
            if not n.corner or n.pos[0] > lim:
                continue
            if ymin + ylim < n.pos[1] < ymax - ylim:
                continue
            for e in (n.incoming, n.outgoing):
                if e is None:
                    continue
                if e.end is n:
                    e.off1 = 0.0
                if e.start is n:
                    e.off0 = 0.0


def _flare_entry_tips(contours, params, em):
    """Push extreme convex tips outward (entry flare, all directions)."""
    pts = [n.pos for c in contours for n in c.nodes]
    if not pts:
        return
    xmin = min(p[0] for p in pts)
    xmax = max(p[0] for p in pts)
    ymin = min(p[1] for p in pts)
    ymax = max(p[1] for p in pts)
    band = params.entry_flare_band_em * em
    cx, cy = 0.5 * (xmin + xmax), 0.5 * (ymin + ymax)
    for c in contours:
        for n in c.nodes:
            if not n.corner:
                continue
            if (n.pos[0] - xmin > band and xmax - n.pos[0] > band
                    and n.pos[1] - ymin > band and ymax - n.pos[1] > band):
                continue
            vx, vy = n.pos[0] - cx, n.pos[1] - cy
            norm = (vx * vx + vy * vy) ** 0.5
            if norm < 1e-6:
                continue
            d = params.entry_flare_em * em
            n.pos = (n.pos[0] + vx / norm * d, n.pos[1] + vy / norm * d)


def bolden_glyph(name, glyph, glyphset, params: BoldParams) -> GlyphResult:
    res = GlyphResult(name=name, glyph=glyph, changed=False, attempts=0)
    if glyph.numberOfContours <= 0:
        return res
    try:
        if params.preclean:
            cs0 = geometry.contours_from_glyph(glyph, glyphset)
            if cs0:
                p0 = geometry.clean_path(geometry.contours_to_path(cs0))
                pen = TTGlyphPen(None)
                p0.draw(pen)
                glyph = pen.glyph()
        contours = geometry.contours_from_glyph(glyph, glyphset)
        if not contours:
            return res
        geometry.detect_corners(contours)
        if params.glyph_scale != 1.0:
            pts = [n.pos for c in contours for n in c.nodes]
            if pts:
                xs = [p[0] for p in pts]
                ys = [p[1] for p in pts]
                cx = 0.5 * (min(xs) + max(xs))
                cy = 0.5 * (min(ys) + max(ys))
                s = params.glyph_scale
                for c in contours:
                    for n in c.nodes:
                        n.pos = np.array([cx + (n.pos[0] - cx) * s,
                                          cy + (n.pos[1] - cy) * s],
                                         dtype=np.float64)
        em = params.upem
        raster = make_raster(contours, ppem=params.ppem, upem=em, ss=params.ss)
        samples = sample_edges(contours, raster, em=em)
        is_latin = False
        if len(name) == 1 and name.isalpha():
            is_latin = True
        elif name in ('zero', 'one', 'two', 'three', 'four', 'five',
                      'six', 'seven', 'eight', 'nine'):
            is_latin = True
        elif name.endswith('-grek') or name.endswith('-cyrl'):
            is_latin = True
        elif name.startswith('uni') and len(name) >= 7:
            try:
                cp = int(name[3:7], 16)
                is_latin = (0x20 <= cp <= 0x7E
                            or 0x370 <= cp <= 0x3FF
                            or 0x400 <= cp <= 0x4FF)
            except ValueError:
                pass
        probe_half_widths(samples, raster, em=em)
        probe_chord(samples, raster, em=em)
        probe_gray(samples, raster, em=em, offset_em=params.gray_sample_em)
        if params.vertical_gray_q > 0.0:
            apply_vertical_gray(samples, params)
        if params.stem_pair_boost and not is_latin:
            apply_stem_pair_boost(contours, params, em)
        probe_clearance(samples, raster, em=em)
        if (params.outer_extra > 0.0 or params.outer_ratio > 0.0) and not is_latin:
            probe_outer(samples, raster, em, params.outer_probe_em, contours)
        local = params
        if is_latin and params.latin_strength > 0.0:
            local = replace(
                local,
                strength=params.latin_strength,
                max_offset=(params.latin_max_offset
                            if params.latin_max_offset > 0.0
                            else local.max_offset),
                k=(params.latin_k if params.latin_k > 0.0 else local.k),
                corner_end_max=False)
        compute_offsets(contours, local, em=em)
        if params.segment_extra > 0.0:
            lim = params.segment_max_len_em * em
            for c in contours:
                for e in c.edges:
                    t = e.tangent(0.5)
                    if abs(t[0]) < 0.2 and e.length() < lim:
                        e.off0 += params.segment_extra
                        e.off1 += params.segment_extra
        propagate_short_arm_offsets(contours, local, em=em)
        apply_continuity(contours, local, em=em)
        if params.hei_mode:
            propagate_hei_terminals(contours, local, em=em)
        if is_latin and params.latin_terminal_taper:
            _taper_latin_terminals(contours, params, em)
        if (params.outer_extra > 0.0 or params.outer_ratio > 0.0) and not is_latin:
            apply_outer_extra(samples, params)
        if params.vertical_uniform and not is_latin:
            geometry.uniform_vertical_offsets(contours, local, em=em)
        if local.diag_extra != 0.0 and not is_latin:
            for c in contours:
                for e in c.edges:
                    if not e.samples:
                        continue
                    t = e.tangent(0.5)
                    if abs(t[0]) <= 0.3 or abs(t[1]) <= 0.3:
                        continue
                    ink = float(np.mean([s.ink for s in e.samples]))
                    if ink <= params.k * 0.8:
                        continue
                    # A 撇折's lower end joins a horizontal/vertical fold;
                    # it is not a free 撇 tip and must not get diag_extra.
                    def _fold_tip(edge):
                        tip = (edge.end if edge.end.pos[1] < edge.start.pos[1]
                               else edge.start)
                        other = (tip.incoming if tip.outgoing is edge
                                 else tip.outgoing)
                        if other is None:
                            return False
                        tt = (other.tangent_start() if other.start is tip
                              else other.tangent_end())
                        return abs(tt[0]) < 0.2 or abs(tt[1]) < 0.2

                    if _fold_tip(e):
                        continue
                    # The opposite side of the same stroke can be the side
                    # that carries the fold; skip it as well.
                    mid = e.start.pos + 0.5 * (e.end.pos - e.start.pos)
                    opp_fold = False
                    for e2 in c.edges:
                        if e2 is e or not e2.samples:
                            continue
                        t2 = e2.tangent(0.5)
                        if float(np.dot(t, t2)) > -0.5:
                            continue
                        mid2 = e2.start.pos + 0.5 * (e2.end.pos - e2.start.pos)
                        if np.hypot(*(mid - mid2)) > 0.18 * em:
                            continue
                        if _fold_tip(e2):
                            opp_fold = True
                            break
                    if opp_fold:
                        continue
                    dx, dy = t
                    if dy > 0:
                        dx, dy = -dx, -dy
                    extra = local.diag_extra if dx < 0 else local.na_extra
                    if extra == 0.0:
                        continue
                    extra *= min(1.0, e.length()
                                 / max(1.0, params.diag_len_ref_em * em))
                    # Root stays put; taper only toward the lower tip.
                    if e.end.pos[1] < e.start.pos[1]:
                        e.off1 = max(0.0, min(params.max_offset,
                                              e.off1 + extra))
                    else:
                        e.off0 = max(0.0, min(params.max_offset,
                                              e.off0 + extra))
        if params.diag_tip_taper and not _has_diagonal_fold(contours):
            for c in contours:
                for e in c.edges:
                    if not e.samples:
                        continue
                    t = e.tangent(0.5)
                    if abs(t[0]) <= 0.3 or abs(t[1]) <= 0.3:
                        continue
                    dx, dy = t
                    if dy > 0:
                        dx, dy = -dx, -dy
                    if dx >= 0:
                        continue
                    if e.length() < params.diag_tip_min_len_em * em:
                        continue
                    ink = float(np.mean([s.ink for s in e.samples]))
                    if ink <= params.k * 0.8:
                        continue
                    tip = e.end if e.end.pos[1] < e.start.pos[1] else e.start
                    for ed in (tip.incoming, tip.outgoing):
                        if ed is None:
                            continue
                        if ed.end is tip:
                            ed.off1 = 0.0
                        if ed.start is tip:
                            ed.off0 = 0.0
        tips = []
        if params.serif_tip_em > 0.0 and not is_latin:
            tips = find_serif_tips(contours, raster, params, em=em)
        if tips and params.serif_tip_taper:
            for ci, ni, outgoing, e_v in tips:
                c = contours[ci]
                n = c.nodes[ni]
                for e in (n.incoming, n.outgoing):
                    if e is None:
                        continue
                    if e.end is n:
                        e.off1 = 0.0
                    if e.start is n:
                        e.off0 = 0.0
            tips = []

        if params.glyph_scale != 1.0:
            keep = 1.0 / params.glyph_scale - 1.0
            for c in contours:
                for e in c.edges:
                    if not e.samples:
                        continue
                    t = e.tangent(0.5)
                    if abs(t[1]) > 0.2:
                        continue
                    ink = float(np.mean([s.ink for s in e.samples]))
                    d = 0.5 * ink * keep
                    for s in e.samples:
                        s.off = min(params.max_offset, s.off + d)
                    e.off0 = min(params.max_offset, e.off0 + d)
                    e.off1 = min(params.max_offset, e.off1 + d)

        if params.center_shift_ratio > 0.0 and not is_latin:
            geometry.redistribute_stroke_centers(contours, params, em=em)

        base_path = geometry.contours_to_path(contours)
        orig_clean = geometry.clean_path(base_path)
        res.holes_before = geometry.path_hole_count(orig_clean)
        res.area_before = _path_area(orig_clean)
        res.nodes = sum(len(c.nodes) for c in contours)
        for e in (edge for c in contours for edge in c.edges):
            e.base_off0 = e.off0
            e.base_off1 = e.off1

        cleaned = None
        scale = 1.0
        attempt = 0
        while True:
            attempt += 1
            for e in (edge for c in contours for edge in c.edges):
                e.off0 = e.base_off0 * scale
                e.off1 = e.base_off1 * scale
            try:
                new_contours = geometry.offset_contours(
                    contours, limit=max(params.max_offset_em * em, 1.0))
                if params.vertical_align and not is_latin:
                    geometry.align_vertical_stems(contours, new_contours,
                                                  params, em=em)
                if params.root_preserve and not is_latin:
                    geometry.preserve_thick_roots(contours, new_contours,
                                                  params, em=em)
                if params.turn_tip_em > 0.0 and not is_latin:
                    geometry.shift_turn_tips(new_contours, params, em=em)
                if tips:
                    apply_serif_tips(new_contours, tips, params, em=em)
                if params.fold_tip_shift_em > 0.0 and not is_latin:
                    _shift_fold_tips(new_contours, params, em)
                if params.entry_flare_em > 0.0:
                    _flare_entry_tips(new_contours, params, em)
                path = geometry.contours_to_path(new_contours)
                if path.bounds is None:
                    raise ValueError("empty path after offset")
                if params.postclean:
                    try:
                        cleaned = geometry.clean_path(path)
                    except pathops.PathOpsError:
                        # Dense intersections can defeat pathops simplify().
                        # Keeping the already-offset, unsimplified path preserves
                        # the requested weight; the TTF renderer uses nonzero
                        # winding, so this is preferable to shrinking the offset.
                        cleaned = path
                else:
                    cleaned = path
            except (pathops.PathOpsError, ValueError):
                # Very dense outline intersections can make pathops simplify()
                # fail at the full offset.  Treat this like a lost counter:
                # retry with a smaller offset before giving up on the glyph.
                # Pathops failures can need a few more steps than a normal
                # counter retry; this does not change the counter-loss budget.
                if attempt > max(params.max_retries, 8):
                    raise
                scale *= params.retry_scale
                continue
            holes = geometry.path_hole_count(cleaned)
            # A *new* counter (a narrow gap closing into a hole) is a normal
            # consequence of a heavier weight in dense glyphs.  Only the loss
            # of an existing counter is a real legibility failure.
            if holes >= res.holes_before:
                break
            if attempt > params.max_retries:
                break
            scale *= params.retry_scale

        res.attempts = attempt
        res.holes_after = geometry.path_hole_count(cleaned)
        res.area_after = _path_area(cleaned)
        offsets = [s.off for c in contours for e in c.edges for s in e.samples]
        if offsets:
            res.max_offset = float(max(offsets))
            res.mean_offset = float(np.mean(offsets))
        res.glyph = glyph_from_path(cleaned)
        res.changed = res.glyph.numberOfContours > 0
        res.debug = {
            "ink": [s.ink for c in contours for e in c.edges for s in e.samples],
            "gray": [s.gray for c in contours for e in c.edges for s in e.samples],
            "off": [s.off for c in contours for e in c.edges for s in e.samples],
            "half_width": [s.half_width for c in contours for e in c.edges for s in e.samples],
        }
        return res
    except Exception as exc:  # pragma: no cover - defensive
        import os
        if os.environ.get("BOLDAUTO_DEBUG"):
            raise
        res.error = f"{type(exc).__name__}: {exc}"
        return res
