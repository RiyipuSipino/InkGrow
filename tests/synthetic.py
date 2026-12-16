"""Synthetic Ming-like test font (no external font needed)."""

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen


def _rect(x0, y0, x1, y1):
    pen = TTGlyphPen(None)
    pts = [(x0, y0), (x0, y1), (x1, y1), (x1, y0)]
    pen.moveTo(pts[0])
    for p in pts[1:]:
        pen.lineTo(p)
    pen.closePath()
    return pen.glyph()


def _ring():
    pen = TTGlyphPen(None)
    pts = [(300, 300), (300, 1748), (1748, 1748), (1748, 300)]
    pen.moveTo(pts[0])
    for p in pts[1:]:
        pen.lineTo(p)
    pen.closePath()
    pts = [(700, 700), (1348, 700), (1348, 1348), (700, 1348)]
    pen.moveTo(pts[0])
    for p in pts[1:]:
        pen.lineTo(p)
    pen.closePath()
    return pen.glyph()


def _cross():
    pen = TTGlyphPen(None)
    for pts in (
        [(300, 900), (1748, 900), (1748, 1100), (300, 1100)],
        [(900, 300), (1100, 300), (1100, 1748), (900, 1748)],
    ):
        pen.moveTo(pts[0])
        for p in pts[1:]:
            pen.lineTo(p)
        pen.closePath()
    return pen.glyph()


def build_synthetic(path):
    upem = 2048
    glyphs = {
        ".notdef": TTGlyphPen(None).glyph(),
        "thin": _rect(900, 300, 940, 1748),
        "ring": _ring(),
        "cross": _cross(),
        "quad": _rect(300, 300, 1748, 1748),
    }
    fb = FontBuilder(upem, isTTF=True)
    fb.setupGlyphOrder(list(glyphs))
    fb.setupCharacterMap({ord("t"): "thin", ord("r"): "ring",
                          ord("c"): "cross", ord("q"): "quad"})
    fb.setupGlyf(glyphs)
    fb.setupHorizontalMetrics({n: (2048, 0) for n in glyphs})
    fb.setupHorizontalHeader(ascent=1800, descent=-200)
    fb.setupNameTable({"familyName": "Synthetic Ming", "styleName": "Regular"})
    fb.setupOS2(sTypoAscender=1800, sTypoDescender=-200,
                usWinAscent=1800, usWinDescent=200)
    fb.setupPost()
    fb.save(path)
    return str(path)
