"""Command line interface for InkGrow."""

from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import asdict

from fontTools import subset
from fontTools.ttLib import TTFont

from . import preview
from .bolden import BoldParams, bolden_glyph
from .font import build_bold
from .presets import PRESETS


def subset_font(src, dst, text):
    font = TTFont(src)
    options = subset.Options()
    options.layout_features = ["*"]
    options.name_IDs = ["*"]
    options.name_legacy = True
    options.name_languages = ["*"]
    options.notdef_outline = True
    options.recalc_bounds = True
    options.drop_tables = []
    ss = subset.Subsetter(options=options)
    ss.populate(text=text)
    ss.subset(font)
    font.save(dst)
    return dst


def _parse_value(v):
    low = v.lower()
    if low in ("true", "false"):
        return low == "true"
    try:
        return int(v)
    except ValueError:
        pass
    try:
        return float(v)
    except ValueError:
        return v


def load_params(args):
    if args.config:
        cfg = json.load(open(args.config, encoding="utf-8"))
        params = dict(cfg.get("params", {}))
        weight = cfg.get("weight", 500)
        style = cfg.get("style", "Medium")
        rename = cfg.get("rename", True)
    else:
        preset = PRESETS[args.preset]
        params = dict(preset["params"])
        weight = preset["weight"]
        style = preset.get("style", "Bold")
        rename = preset["rename"]
    for item in args.set or []:
        if "=" not in item:
            raise SystemExit(f"--set expects key=value, got {item!r}")
        key, val = item.split("=", 1)
        if not hasattr(BoldParams, key):
            raise SystemExit(f"unknown parameter: {key}")
        params[key] = _parse_value(val)
    if args.weight is not None:
        weight = args.weight
    if args.rename:
        rename = True
    if args.no_rename:
        rename = False
    return BoldParams(**params), weight, rename, style


def cmd_build(args):
    params, weight, rename, style = load_params(args)
    stats = build_bold(args.font, args.out, params, jobs=args.jobs,
                       limit=args.limit, rename=rename, weight=weight,
                       style=style)
    print(json.dumps(stats.as_dict(), ensure_ascii=False, indent=2))
    return 0


def cmd_chars(args):
    params, weight, rename, style = load_params(args)
    chars = "".join(dict.fromkeys(args.chars))
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    reg_path = args.out + ".regular.ttf"
    subset_font(args.font, reg_path, chars)
    stats = build_bold(reg_path, args.out, params, jobs=args.jobs,
                       rename=rename, weight=weight, style=style)
    print(json.dumps(stats.as_dict(), ensure_ascii=False, indent=2))
    reg = TTFont(reg_path)
    bold = TTFont(args.out)
    present = [c for c in chars if ord(c) in reg.getBestCmap()]
    metrics = preview.glyph_metrics(reg, bold, present, ppem=256)
    for m in metrics:
        print(f"{m['char']}  ink={m['ink_ratio']:.3f}  "
              f"holes {m['holes_before']}->{m['holes_after']}")
    if args.render:
        preview.contact_sheet(reg, bold, present, args.render,
                              ppem=args.ppem, cols=min(8, max(1, len(present))))
        print("wrote", args.render)
    return 0


def cmd_inspect(args):
    params, _, _, _ = load_params(args)
    font = TTFont(args.font)
    cmap = font.getBestCmap()
    glyf = font["glyf"]
    for ch in args.chars:
        gn = cmap.get(ord(ch))
        if gn is None:
            print(ch, "missing")
            continue
        res = bolden_glyph(gn, glyf[gn], None, params)
        if res.error:
            print(ch, gn, "ERROR", res.error)
            continue
        print(f"{ch} {gn}: nodes {res.nodes} holes "
              f"{res.holes_before}->{res.holes_after} "
              f"offsets max {res.max_offset:.1f} mean {res.mean_offset:.1f} "
              f"attempts {res.attempts}")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="inkgrow",
        description="Ink-aware auto-bolding for static Ming/Song and Hei/Sans typefaces")
    sub = ap.add_subparsers(dest="cmd", required=True)

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--config", default=None,
                        help="JSON with params/weight; overrides --preset")
    common.add_argument("--preset", default="ming-semibold",
                        choices=sorted(PRESETS))
    common.add_argument("--set", action="append", metavar="KEY=VALUE",
                        help="override one parameter; repeatable")
    common.add_argument("--weight", type=int, default=None)
    common.add_argument("--rename", action="store_true",
                        help="rename to the preset's style")
    common.add_argument("--no-rename", action="store_true",
                        help="keep the source names")

    b = sub.add_parser("build", parents=[common], help="build a full font")
    b.add_argument("font")
    b.add_argument("-o", "--out", required=True)
    b.add_argument("--jobs", type=int, default=1)
    b.add_argument("--limit", type=int, default=None)
    b.set_defaults(func=cmd_build)

    c = sub.add_parser("chars", parents=[common],
                       help="build a subset for named characters")
    c.add_argument("font")
    c.add_argument("--chars", required=True)
    c.add_argument("-o", "--out", required=True)
    c.add_argument("--jobs", type=int, default=1)
    c.add_argument("--render", default=None)
    c.add_argument("--ppem", type=int, default=220)
    c.set_defaults(func=cmd_chars)

    i = sub.add_parser("inspect", parents=[common],
                       help="print measurements without writing a font")
    i.add_argument("font")
    i.add_argument("--chars", required=True)
    i.set_defaults(func=cmd_inspect)

    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
