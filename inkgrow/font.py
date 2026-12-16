"""Font level assembly: run the boldener over a whole font and write a Bold.

Only the outlines change.  Metrics (advance widths), cmap, layout tables and
all naming/licensing records are carried over.  Hinting is removed because the
original instructions belonged to the old outlines; keeping them would put
stale bytecode on brand new points.
"""

from __future__ import annotations

import multiprocessing as mp
import os
import re
import time
from dataclasses import asdict, dataclass, field, replace

from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import ttProgram

from .bolden import BoldParams, bolden_glyph

BOLD_WORD = {
    "en": "Bold",
    "zh_hans": "粗体",
    "zh_hant": "粗體",
    "ko": "볼드",
}


def _kind(lang):
    if lang in (0x804, 0x1004):
        return "zh_hans"
    if lang in (0x0C04, 0x1404):
        return "zh_hant"
    if lang == 0x412:
        return "ko"
    return "en"


def _version(font):
    for rec in font["name"].names:
        if rec.nameID == 5:
            try:
                m = re.search(r"Version\s+([0-9.]+)", rec.toUnicode())
            except Exception:
                continue
            if m:
                return m.group(1)
    try:
        return f"{font['head'].fontRevision:.3f}"
    except Exception:
        return "1.000"


def set_bold_names(font, style="Bold"):
    """Derive family/style names from the source, using an explicit style."""
    name = font["name"]
    families = {}
    for rec in name.names:
        if rec.nameID in (1, 16):
            try:
                s = rec.toUnicode()
            except Exception:
                continue
            if s and s.strip():
                families.setdefault((rec.platformID, rec.platEncID, rec.langID), s)
    en_family = families.get((3, 1, 0x409)) or "Untitled"
    version = _version(font)
    full_en = f"{en_family} {style}"

    for rec in list(name.names):
        nid = rec.nameID
        if nid not in (1, 2, 3, 4, 6, 16, 17):
            continue
        key = (rec.platformID, rec.platEncID, rec.langID)
        family = families.get(key, en_family)
        word = style
        ps = family.replace(" ", "") + "-" + word.replace(" ", "")
        if nid == 1:
            value = family
        elif nid in (2, 17):
            value = word
        elif nid == 4:
            value = f"{family} {word}"
        elif nid == 6:
            value = ps
        elif nid == 16:
            value = family
        else:  # 3
            value = f"{family} {word}:Version {version}"
        name.setName(value, nid, rec.platformID, rec.platEncID, rec.langID)

    # typographic family/subfamily, if the source did not carry them
    for lang, plat, enc in ((0x409, 3, 1), (0x804, 3, 1), (0x0C04, 3, 1),
                            (0x412, 3, 1)):
        family = families.get((plat, enc, lang), en_family)
        name.setName(family, 16, plat, enc, lang)
        name.setName(style, 17, plat, enc, lang)
    name.setName(full_en, 4, 3, 1, 0x409)
    name.setName(f"{en_family.replace(' ', '')}-{style.replace(' ', '')}",
                 6, 3, 1, 0x409)


def set_bold_metrics(font, weight=700, style="Bold"):
    os2 = font["OS/2"]
    os2.usWeightClass = int(weight)
    if int(weight) >= 700 or style == "Bold":
        os2.fsSelection = (os2.fsSelection & ~0x40) | 0x20
    else:
        os2.fsSelection = (os2.fsSelection & ~0x20) | 0x40
    if hasattr(os2, "panose") and os2.panose is not None:
        os2.panose.bWeight = max(1, min(10, int(round(weight / 100.0))))
    if int(weight) >= 700 or style == "Bold":
        font["head"].macStyle |= 0x1
    else:
        font["head"].macStyle &= ~0x1
    try:
        font["head"].fontRevision = float(_version(font))
    except Exception:
        pass


def strip_hinting(font):
    for tag in ("fpgm", "prep", "cvt "):
        if tag in font:
            del font[tag]
    # outlines produced by TTGlyphPen carry an empty instruction program; any
    # glyph that was left untouched is empty or will be cleared by the caller
    glyf = font["glyf"]
    for glyph in glyf.glyphs.values():
        try:
            if getattr(glyph, "program", None) is None:
                glyph.program = ttProgram.Program()
                glyph.program.fromBytecode(b"")
        except Exception:
            pass


def update_sidebearings(font, names):
    hmtx = font["hmtx"]
    glyf = font["glyf"]
    for n in names:
        try:
            advance, _ = hmtx[n]
            hmtx[n] = (advance, glyf[n].xMin)
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Multiprocessing
# ---------------------------------------------------------------------------

_WORKER = {}


def _init_worker(path, params_dict):
    _WORKER["font"] = TTFont(path, lazy=True)
    _WORKER["params"] = BoldParams(**params_dict)


def _process_batch(names):
    font = _WORKER["font"]
    glyf = font["glyf"]
    params = _WORKER["params"]
    out = []
    for name in names:
        try:
            glyph = glyf[name]
            res = bolden_glyph(name, glyph, None, params)
            out.append((name, res.glyph, res.error, res.max_offset,
                        res.mean_offset, res.holes_before, res.holes_after,
                        res.attempts, res.nodes))
        except Exception as exc:  # pragma: no cover - defensive
            out.append((name, None, f"{type(exc).__name__}: {exc}",
                        0.0, 0.0, 0, 0, 0, 0))
    return out


@dataclass
class FontStats:
    total_glyphs: int = 0
    processed: int = 0
    changed: int = 0
    errors: int = 0
    empty: int = 0
    composites: int = 0
    mean_offset: float = 0.0
    max_offset: float = 0.0
    hole_changes: int = 0
    seconds: float = 0.0
    error_samples: list = field(default_factory=list)

    def as_dict(self):
        d = asdict(self)
        return d


def _scale_params_to_upem(params: BoldParams, upem: float) -> BoldParams:
    if not upem or abs(upem - params.upem) < 1e-9:
        return replace(params, upem=upem)
    s = float(upem) / float(params.upem)
    return replace(
        params,
        upem=float(upem),
        k=params.k * s,
        max_offset=params.max_offset * s,
        outer_min=params.outer_min * s,
        outer_max=params.outer_max * s,
        diag_extra=params.diag_extra * s,
        na_extra=params.na_extra * s,
    )


def build_bold(src, dst, params: BoldParams | None = None, jobs=1,
               names=None, limit=None, progress=True, rename=True,
               weight=700, style="Bold"):
    params = params or BoldParams()
    t0 = time.perf_counter()
    font = TTFont(src, lazy=True)
    if "fvar" in font:
        raise ValueError(
            "variable font detected: InkGrow modifies static glyf outlines "
            "and does not rebuild gvar/fvar. Instantiate a static instance "
            "first, e.g. fontTools.varLib.instancer.instantiateVariableFont"
            "(font, {'wght': 400})")
    glyf = font["glyf"]
    params = _scale_params_to_upem(params, font["head"].unitsPerEm)
    order = list(font.getGlyphOrder())

    todo = []
    empty = 0
    composites = 0
    for n in order:
        g = glyf[n]
        if g.numberOfContours == 0:
            empty += 1
            continue
        if g.numberOfContours < 0:
            composites += 1
            continue
        todo.append(n)
    if names is not None:
        wanted = set(names)
        todo = [n for n in todo if n in wanted]
    if limit is not None:
        todo = todo[:limit]

    stats = FontStats(total_glyphs=len(order), empty=empty,
                      composites=composites)
    offsets = []
    max_off = 0.0
    errors = []
    hole_changes = 0

    chunk = 400
    batches = [todo[i:i + chunk] for i in range(0, len(todo), chunk)]

    if jobs <= 1:
        _init_worker(src, asdict(params))
        results_iter = map(_process_batch, batches)
        pool = None
    else:
        pool = mp.Pool(processes=jobs, initializer=_init_worker,
                       initargs=(src, asdict(params)))
        results_iter = pool.imap(_process_batch, batches)

    done = 0
    t_start = time.perf_counter()
    for batch_res in results_iter:
        for (name, glyph, err, maxo, meano, hb, ha, attempts, nodes) in batch_res:
            done += 1
            if err:
                errors.append((name, err))
                continue
            if glyph is None:
                continue
            glyf[name] = glyph
            stats.changed += 1
            offsets.append(meano)
            max_off = max(max_off, maxo)
            if hb != ha:
                hole_changes += 1
        if progress:
            elapsed = time.perf_counter() - t_start
            rate = done / max(elapsed, 1e-6)
            eta = (len(todo) - done) / max(rate, 1e-6)
            print(f"  {done}/{len(todo)} glyphs  {rate:.1f}/s  "
                  f"elapsed {elapsed/60:.1f} min  eta {eta/60:.1f} min",
                  flush=True)

    if pool is not None:
        pool.close()
        pool.join()
    else:
        try:
            _WORKER["font"].close()
        except Exception:
            pass
        _WORKER.clear()

    stats.processed = done
    stats.errors = len(errors)
    stats.error_samples = errors[:20]
    stats.mean_offset = float(sum(offsets) / len(offsets)) if offsets else 0.0
    stats.max_offset = max_off
    stats.hole_changes = hole_changes

    if rename:
        set_bold_names(font, style)
    set_bold_metrics(font, weight, style)
    strip_hinting(font)
    update_sidebearings(font, [n for n in todo if n in glyf])
    try:
        font["maxp"].recalc(font)
    except Exception:
        pass

    os.makedirs(os.path.dirname(os.path.abspath(dst)), exist_ok=True)
    font.save(dst)
    try:
        font.close()
    except Exception:
        pass
    stats.seconds = time.perf_counter() - t0
    return stats
