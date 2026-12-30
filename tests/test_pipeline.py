import json
from pathlib import Path

from fontTools.ttLib import TTFont

from inkgrow import BoldParams, build_bold
from inkgrow import preview
from inkgrow.presets import PRESETS


def _params(name):
    return BoldParams(**PRESETS[name]["params"])


def _holes(font, name):
    from inkgrow import geometry
    cs = geometry.contours_from_glyph(font["glyf"][name])
    path = geometry.clean_path(geometry.contours_to_path(cs))
    return geometry.path_hole_count(path)


def test_thin_stroke_stays(synthetic_font, tmp_path):
    out = tmp_path / "thin.ttf"
    params = _params("ming-semibold")
    stats = build_bold(synthetic_font, out, params, jobs=1, rename=False)
    assert stats.errors == 0
    src = TTFont(synthetic_font)
    dst = TTFont(out)
    assert src["glyf"]["thin"].xMin == dst["glyf"]["thin"].xMin
    assert src["glyf"]["thin"].xMax == dst["glyf"]["thin"].xMax
    assert src["glyf"]["thin"].yMin == dst["glyf"]["thin"].yMin
    assert src["glyf"]["thin"].yMax == dst["glyf"]["thin"].yMax


def test_counter_and_advance_preserved(synthetic_font, tmp_path):
    out = tmp_path / "ring.ttf"
    params = _params("ming-bold")
    stats = build_bold(synthetic_font, out, params, jobs=1, rename=False)
    assert stats.errors == 0
    assert stats.hole_changes == 0
    src = TTFont(synthetic_font)
    dst = TTFont(out)
    for name in ("ring", "cross", "quad"):
        assert _holes(src, name) == _holes(dst, name)
    metrics = preview.glyph_metrics(src, dst, ["r", "c", "q"], ppem=128)
    for m in metrics:
        assert m["holes_after"] == m["holes_before"]
        assert m["ink_ratio"] > 1.0


def test_advance_widths_unchanged(synthetic_font, tmp_path):
    out = tmp_path / "adv.ttf"
    build_bold(synthetic_font, out, _params("ming-semibold"), jobs=1, rename=False)
    src = TTFont(synthetic_font)
    dst = TTFont(out)
    for name in src.getGlyphOrder():
        assert src["hmtx"][name][0] == dst["hmtx"][name][0]


def test_json_preset_shape():
    semibold = PRESETS["ming-semibold"]["params"]
    bold = PRESETS["ming-bold"]["params"]
    assert semibold["strength"] > 1.0
    assert bold["strength"] > semibold["strength"]
    json.dumps(semibold)  # serialisable


def test_public_presets_have_two_equal_families():
    for family in ("ming", "hei"):
        for weight in ("light", "medium", "semibold", "bold"):
            assert f"{family}-{weight}" in PRESETS
    for old in ("base", "heavy", "extreme", "hei"):
        assert old not in PRESETS
