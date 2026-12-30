"""Built-in parameter presets for Ming/Song and Hei/Sans typefaces."""

from __future__ import annotations

# Ming/Song: width-gated growth with frame, diagonal and serif controls.
MING_BASE = {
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

MING_LIGHT_PARAMS = {
    **MING_BASE,
    "strength": -0.55,
}

MING_MEDIUM_PARAMS = dict(MING_BASE)

MING_SEMIBOLD_PARAMS = {
    **MING_BASE,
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

MING_BOLD_PARAMS = {
    **MING_SEMIBOLD_PARAMS,
    "strength": 1.5,
    "serif_tip_ratio": 1.0,
}

# Hei/Sans: an independent family using a uniform mechanical offset.  The
# width law (k/strength) is not used; vertical and horizontal strokes have
# separate grey brakes.
HEI_BASE = {
    **MING_SEMIBOLD_PARAMS,
    "hei_mode": True,
    "preclean": True,
    "vertical_align": False,
    "vertical_uniform": False,
    "center_shift_ratio": 0.4,
    "root_preserve": False,
    "hei_uniform_em": 0.0,
    "hei_target_em": 0.0,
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

HEI_LIGHT_PARAMS = {
    **HEI_BASE,
    "hei_uniform_em": -0.015,
    # Keep thin strokes at a minimum width so shrinking does not merge
    # counters (蜂/酸/蠱 in the 300-character Source Han Sans check).
    "hei_target_em": 0.034,
}

HEI_MEDIUM_PARAMS = {
    **HEI_BASE,
    "hei_uniform_em": 0.001,
}

HEI_SEMIBOLD_PARAMS = {
    **HEI_BASE,
    "hei_uniform_em": 0.004,
}

HEI_BOLD_PARAMS = {
    **HEI_BASE,
    "hei_uniform_em": 0.007,
}

PRESETS = {
    "ming-light": {
        "params": MING_LIGHT_PARAMS, "weight": 300, "style": "Light",
        "rename": True,
    },
    "ming-medium": {
        "params": MING_MEDIUM_PARAMS, "weight": 500, "style": "Medium",
        "rename": True,
    },
    "ming-semibold": {
        "params": MING_SEMIBOLD_PARAMS, "weight": 600, "style": "SemiBold",
        "rename": True,
    },
    "ming-bold": {
        "params": MING_BOLD_PARAMS, "weight": 700, "style": "Bold",
        "rename": True,
    },
    "hei-light": {
        "params": HEI_LIGHT_PARAMS, "weight": 300, "style": "Light",
        "rename": True,
    },
    "hei-medium": {
        "params": HEI_MEDIUM_PARAMS, "weight": 500, "style": "Medium",
        "rename": True,
    },
    "hei-semibold": {
        "params": HEI_SEMIBOLD_PARAMS, "weight": 600, "style": "SemiBold",
        "rename": True,
    },
    "hei-bold": {
        "params": HEI_BOLD_PARAMS, "weight": 700, "style": "Bold",
        "rename": True,
    },
}
