"""Built-in parameter presets for general Ming/Song typefaces."""

from __future__ import annotations

BASE = {
    "k": 65.0,
    "strength": 0.55,
    "max_offset": 50.0,
    "gray_protect": 0.45,
    "gray_lo": 0.58,
    "gray_hi": 0.85,
    "gray_sample_em": 0.004,
    "clearance_ratio": 0.30,
    "continuity": 0.55,
    "vertical_align": True,
    "vertical_uniform": True,
    "center_shift_ratio": 0.4,
    "root_preserve": True,
    "serif_tip_em": 0.01,
    "serif_tip_ratio": 0.5,
    # Sharpen the free 撇 tip; the global width law otherwise keeps it blunt
    # even at Medium.  Hei does not use the Ming diagonal taper.
    "diag_tip_taper": True,
    "simple_no_gray": False,
    "gray_hband_mask": False,
    "middle_stem_policy": False,
    "ma_gray_boost": 0.0,
    "density_protect": 0.0,
    "frame_extra": 0.0,
    "bbox_extra": 0.0,
    "inner_extra": 0.0,
}

HEAVY = {
    **BASE,
    "strength": 1.1,
    "gray_protect": 0.75,
    "gray_lo": 0.52,
    "gray_hi": 0.60,
    "gray_sample_em": 0.0,
    "gray_max_ink": 1.3,
    "stem_pair_boost": True,
    "stem_pair_gray": 0.58,
    "outer_ratio": 0.12,
    "outer_min": 6.0,
    "outer_max": 12.0,
    "outer_h_ratio": 0.0,
    "diag_extra": -12.0,
    "diag_len_ref_em": 0.55,
    "na_extra": 0.0,
    "serif_tip_ratio": 0.5,
}

EXTREME = {
    **HEAVY,
    "strength": 1.5,
    "serif_tip_ratio": 1.0,
}

# Sans/Hei: horizontal strokes are structural.  They receive the same frame
# extra as verticals, have their own grey brake (not the vertical width gate),
# and are not subjected to the Ming 撇 taper.
HEI = {
    **HEAVY,
    "hei_mode": True,
    "preclean": True,
    "vertical_align": False,
    "vertical_uniform": False,
    "center_shift_ratio": 0.4,
    "root_preserve": False,
    # Uniform mechanical offset; no width-proportional growth.  The Ming
    # grey/clearance experience is borrowed, but not its width law.
    "hei_uniform_em": 0.015,
    "k": 0.0,
    "strength": 0.0,
    "max_offset": 250.0,
    "max_offset_em": 0.20,
    "clearance_ratio": 0.45,
    "clearance_gray_skip": 0.60,
    "gray_protect": 0.60,
    "gray_floor": 0.75,
    "gray_lo": 0.52,
    "gray_hi": 0.60,
    "gray_max_ink": 0.0,
    "gray_h_protect": 0.60,
    "gray_h_lo": 0.52,
    "gray_h_hi": 0.60,
    "gray_h_max_ink": 0.0,
    "hei_power": 1.0,
    "hei_h_strength": 1.0,
    "hei_h_k": 0.0,
    "hei_terminal_bold": 0.0,
    # Mechanical direction: no frame/terminal/stem exceptions.
    "outer_ratio": 0.0,
    "outer_h_ratio": 0.0,
    "stem_pair_boost": False,
    "arm_bold": False,
    "diag_extra": 0.0,
    "na_extra": 0.0,
    "serif_tip_em": 0.0,
    "turn_tip_em": 0.0,
    "diag_tip_taper": False,
}

MING_MEDIUM = {"params": BASE, "weight": 500, "style": "Medium",
               "rename": True}
MING_SEMIBOLD = {"params": HEAVY, "weight": 600, "style": "SemiBold",
                 "rename": True}
MING_BOLD = {"params": EXTREME, "weight": 700, "style": "Bold",
             "rename": True}

PRESETS = {
    # Public InkGrow Ming names.  The old keys are compatibility aliases.
    "medium": MING_MEDIUM,
    "semibold": MING_SEMIBOLD,
    "bold": MING_BOLD,
    "hei": {"params": HEI, "weight": 900, "style": "Hei", "rename": True},
    "base": MING_MEDIUM,
    "heavy": MING_SEMIBOLD,
    "extreme": MING_BOLD,
}
