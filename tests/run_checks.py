"""Run the test suite without pytest (for environments without pytest)."""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fontTools.ttLib import TTFont

from inkgrow import BoldParams, build_bold, preview
from inkgrow.presets import PRESETS
from tests.synthetic import build_synthetic


def holes(font, name):
    from inkgrow import geometry
    cs = geometry.contours_from_glyph(font["glyf"][name])
    path = geometry.clean_path(geometry.contours_to_path(cs))
    return geometry.path_hole_count(path)


def main():
    src = build_synthetic(os.path.join(tempfile.gettempdir(), "inkgrow-syn.ttf"))
    out = os.path.join(tempfile.gettempdir(), "inkgrow-syn-bold.ttf")
    st = build_bold(src, out, BoldParams(**PRESETS["ming-semibold"]["params"]),
                    jobs=1, rename=False)
    assert st.errors == 0, st.error_samples
    assert st.hole_changes == 0
    a, b = TTFont(src), TTFont(out)
    thin_a, thin_b = a["glyf"]["thin"], b["glyf"]["thin"]
    assert (thin_a.xMin, thin_a.xMax, thin_a.yMin, thin_a.yMax) == \
           (thin_b.xMin, thin_b.xMax, thin_b.yMin, thin_b.yMax)
    for n in ("ring", "cross", "quad"):
        assert holes(a, n) == holes(b, n)
    m = preview.glyph_metrics(a, b, ["t", "r", "c", "q"], ppem=128)
    assert all(x["holes_after"] == x["holes_before"] for x in m)
    assert all(x["ink_ratio"] >= 1.0 for x in m)
    for n in a.getGlyphOrder():
        assert a["hmtx"][n][0] == b["hmtx"][n][0]
    print("synthetic checks passed:", len(m), "glyphs; holes and advances ok")


if __name__ == "__main__":
    main()
