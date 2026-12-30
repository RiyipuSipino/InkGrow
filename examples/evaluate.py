"""Reproduce the 300-character evaluation table.

Usage:
    python examples/evaluate.py path/to/Regular.ttf path/to/chars.txt
"""
import argparse
import os
import sys
import tempfile
from pathlib import Path

from fontTools.ttLib import TTFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from inkgrow import BoldParams, build_bold, preview
from inkgrow.cli import subset_font
from inkgrow.presets import PRESETS


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("font")
    ap.add_argument("chars", help="UTF-8 text file with the test characters")
    ap.add_argument("-o", "--out", default="out/eval")
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--presets", nargs="+",
                    default=["ming-light", "ming-medium", "ming-semibold",
                             "ming-bold"])
    args = ap.parse_args()

    text = "".join(dict.fromkeys(Path(args.chars).read_text(encoding="utf-8")))
    chars = list(text)
    os.makedirs(args.out, exist_ok=True)
    reg = os.path.join(args.out, "regular.ttf")
    subset_font(args.font, reg, text)
    reg_font = TTFont(reg)
    print(f"chars={len(chars)}")
    for name in args.presets:
        p = PRESETS[name]
        out = os.path.join(args.out, name + ".ttf")
        st = build_bold(reg, out, BoldParams(**p["params"]),
                        jobs=args.jobs, rename=False, weight=p["weight"])
        bold = TTFont(out)
        m = preview.glyph_metrics(reg_font, bold, chars, ppem=256)
        ink = sum(x["ink_ratio"] for x in m) / len(m)
        lost = [x["char"] for x in m if x["holes_after"] < x["holes_before"]]
        adv = sum(1 for n in reg_font.getGlyphOrder()
                  if reg_font["hmtx"][n][0] != bold["hmtx"][n][0])
        print(f"{name:8s} ink={ink:.4f} lost={len(lost)} "
              f"advance_mismatch={adv} errors={st.errors}")
        preview.contact_sheet(reg_font, bold, chars,
                              os.path.join(args.out, f"{name}_sheet.png"),
                              ppem=160, cols=8)


if __name__ == "__main__":
    main()
