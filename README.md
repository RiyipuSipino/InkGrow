# InkGrow

**Ink-aware automatic bolding for static Ming/Song and Hei/Sans typefaces.**

InkGrow grows an existing Regular weight into a heavier weight by moving the
outline outward according to how much ink is already there.  Thick stems grow,
thin hairlines do not, counters are protected, and a set of structural controls
keeps frames, junctions, left-falling (撇) and right-falling (捺) strokes from
collapsing at heavy weights.

Two independent typeface families are included:

- **Ming/Song**: width-gated growth plus frame, 撇/捺 and serif controls.
- **Hei/Sans**: its own uniform mechanical offset model with independent
  vertical/horizontal grey brakes and contour-union control.

- Python 3.10+
- Input: static TrueType (`.ttf`, quadratic `glyf`), any `unitsPerEm`
- Output: a new `.ttf`; advances, cmap and layout are carried over
- No character lists, no hand-edited per-glyph exceptions
- Deterministic: same input + same parameters = same output

> The code is released under MIT. Generated fonts remain derivative works of
> the input font and follow the input font's license. See `NOTICE`.

---

## 1. Install

```bash
git clone https://github.com/RiyipuSipino/InkGrow.git
cd inkgrow
python -m pip install -e ".[dev]"
```

Dependencies: `fonttools`, `numpy`, `scipy`, `skia-pathops` (imported as `pathops`), `Pillow`.

## 2. Quick start

```bash
# Full font, SemiBold preset (weight 600)
inkgrow build Input-Regular.ttf -o Output-SemiBold.ttf --preset ming-semibold --jobs 2

# A small subset, with a proof sheet
inkgrow chars Input-Regular.ttf --chars 永東國酬愛 --preset ming-semibold \
    -o out/test.ttf --render out/test.png

# Measurements only, no font written
inkgrow inspect Input-Regular.ttf --chars 永東國 --preset ming-semibold
```

The same commands are available as a module:

```bash
python -m inkgrow build Input-Regular.ttf -o Output-SemiBold.ttf --preset ming-semibold
```

## 3. Presets

Ming/Song and Hei/Sans are independent families.  Each has the same four
weights, and all presets in a family share that family's geometric model.

### Ming/Song

| Preset | Weight | Character |
|---|---:|---|
| `ming-light` | 300 | Light; inward offsets (`strength = -0.55`) |
| `ming-medium` | 500 | Medium |
| `ming-semibold` | 600 | SemiBold; the default preset |
| `ming-bold` | 700 | Bold; full serif-tip restoration |

### Hei/Sans

| Preset | Uniform offset | Target weight | Character |
|---|---:|---:|---|
| `hei-light` | −0.015 em + 0.034 em minimum width | 300 | Light; inward offset, thin strokes protected |
| `hei-medium` | 0.001 em | 500 | Medium |
| `hei-semibold` | 0.004 em | 600 | SemiBold |
| `hei-bold` | 0.007 em | 700 | Bold |

`--set key=value` overrides a single parameter without editing files:

```bash
inkgrow build Input.ttf -o Out.ttf --preset ming-semibold --set outer_ratio=0.10
```

### Hei/Sans family

Hei/Sans is an independent family, not a Ming/Song weight.  `--preset hei-bold`
(and `hei-light`, `hei-medium`, `hei-semibold`) uses a **uniform mechanical
offset** in both directions.

- `hei_uniform_em`: per-preset offset (see the table above); `hei_target_em` is
  the minimum stroke width that protects thin strokes in `hei-light`;
- `preclean = true`: Source Han Sans VF has overlapping contours and mixed hole
  winding; pathops unions them before offsetting;
- `postclean = true`: a final pathops union after offsetting; set
  `--set postclean=false` together with `--set preclean=false` to skip both
  merges (still not a guarantee of point-compatible masters);
- `clearance_ratio = 0.45`, `clearance_gray_skip = 0.60`;
- independent vertical/horizontal grey (`gray_protect`, `gray_h_protect`);
- `gray_floor = 0.75`, no frame/terminal/stem exceptions in the presets;
- `k` and `strength` do not drive Hei.

The uniform push follows the standard FreeType `FT_Outline_Embolden`
semantics; pathops is used only for cleanup.

A JSON config can be used instead of a preset:

```bash
inkgrow build Input.ttf -o Out.ttf --config presets/ming-semibold.json
```

## 4. How it works (short version)

The Ming/Song family works as follows; Hei/Sans uses its own uniform-offset
model described above.

1. **Measure the ink at every outline sample** with a boundary-local tangent
   disc / distance transform.  The measured length is the local stroke width.
2. **Gate by width.**  Strokes thinner than `k` are left untouched; thicker
   strokes grow by `strength * (width - k/2)`, capped by `max_offset`.
3. **Brake near other ink.**  A clearance pass stops growth before two strokes
   touch; a blurred local-ink (“grey”) pass reduces growth at dark concave
   junctions.
4. **Keep one side continuous.**  When a side is split by a crossing, its
   offsets are blended toward a robust chain value so the stem does not acquire
   a waist.
5. **Apply Ming/Song structural controls** (all optional, all geometric):
   - width gate for thick stems (`gray_max_ink`);
   - parallel-stem boost (林/麻-like pairs, no glyph names);
   - exterior-frame boost (vertical frame only, proportional to frame width);
   - left-falling taper (撇), root preserved; right-falling (捺) untouched;
   - right serif-tip restoration (横折).

A technical description and the evaluation protocol are in
[`docs/method.md`](docs/method.md) and [`docs/evaluation.md`](docs/evaluation.md).
The publication draft is maintained separately and is not included in this
repository.

## 5. Core parameters

These are the stable, documented parameters.  The full list is in
[`docs/parameters.md`](docs/parameters.md); fields not used by the public
presets are experimental.

| Key | Default (ming-semibold) | Meaning |
|---|---:|---|
| `k` | 65 | Dead zone in font units at 2048 upem; thinner strokes do not grow |
| `strength` | 1.1 | Growth factor on the excess half-width |
| `max_offset` | 50 | Hard cap per side, at 2048 upem |
| `clearance_ratio` | 0.30 | Stop when the remaining gap is below 30% |
| `continuity` | 0.55 | Blend split sides toward the chain median |
| `gray_protect` | 0.75 | Strength of the local-ink brake |
| `gray_lo`, `gray_hi` | 0.52, 0.60 | Grey interval over which the brake ramps |
| `gray_max_ink` | 1.3 | Width gate: edges wider than 1.3·k ignore the grey brake |
| `stem_pair_boost` | true | Boost close parallel thick stems |
| `outer_ratio` | 0.12 | Exterior vertical frame extra = 12% of frame width, clamped |
| `outer_min`, `outer_max` | 6, 12 | Clamp for the frame extra at 2048 upem |
| `diag_extra` | −12 | Left-falling taper at the tip, scaled by edge length |
| `na_extra` | 0 | Right-falling adjustment (0 = untouched) |
| `serif_tip_ratio` | 0.5 | How much of the right serif tip to restore (1.0 for Bold) |
| `serif_tip_max_group_em` | 0.06 | Longest tip group (em); longer groups are stroke junctions, not serifs |

All length parameters are in font units at a reference `upem=2048`; they are
scaled automatically to the input font's `unitsPerEm`.

## 6. Input and output guarantees

**Input**

- Static TrueType with quadratic `glyf` outlines.
- Simple glyphs are processed; **composite glyphs are counted and skipped**
  (reported in `stats.composites`) and remain as in the source.
- Any `unitsPerEm`; `k`, `max_offset` and frame clamps are rescaled.
- CFF/CFF2 and colour fonts are not supported.
- A variable font must be instantiated to a static instance first; the
  pipeline does not rebuild `gvar`/`fvar`.  This is a variation-table
  limitation, separate from unmerged contours (which `preclean` handles).

**Output**

- Only outlines and weight metadata are changed; `cmap`, layout tables,
  advances, vertical metrics and names (unless `--rename`) are carried over.
- Hinting is removed: the original instructions refer to the old outlines.
- Counters are preserved; a counter change is treated as a hard error in the
  audit and reported in `stats.hole_changes`.
- The tool is deterministic and does not call a network service.

## 7. Evaluation snapshot

A 300-character set spanning enclosures, radicals, complex/rare characters,
traditional/simplified pairs and numerals was used for manual review.

| Version | Mean ink / Regular | Counter loss |
|---|---:|---:|
| Regular | 1.000 | — |
| Light | 0.9356 | 0 |
| Medium | 1.1574 | 0 |
| SemiBold | 1.3264 | 0 |
| Bold | 1.4269 | 0 |

Hei/Sans on the 300-character Source Han Sans check:

| Preset | Mean ink / Regular | Counter loss |
|---|---:|---:|
| `hei-light` | 0.9417 | 0 |
| `hei-medium` | 1.2236 | 0 |
| `hei-semibold` | 1.3246 | 0 |
| `hei-bold` | 1.4325 | 0 |

The exact numbers, commands and the manual-review sheet are in
[`docs/evaluation.md`](docs/evaluation.md).

## 8. Repository layout

```
inkgrow/            core package
  bolden.py         per-glyph pipeline and parameters
  measure.py        ink, grey, clearance, continuity
  stempair.py       parallel-stem control
  outer.py          exterior-frame topology
  seriftip.py       horizontal/vertical serif tips
  font.py           font assembly, upem scaling, naming
  cli.py            command line interface
presets/            ming-* and hei-* JSON configs
docs/               parameters, method, evaluation, open-source guide
tests/              synthetic-font unit tests (no external font needed)
```

## 9. Limitations

- The controls are global and geometric; unusual constructions can still need
  a designer's eye.  The 300-character sheet is the recommended acceptance
  test before a release.
- Composite glyphs are skipped rather than decomposed.
- Very small counters can still limit growth; the clearance pass reports no
  counter loss but may leave a glyph lighter than requested.
- The output is not a variable font and does not preserve hinting.
- `preclean` merges overlapping contours and can change contour/point counts
  and hole counts.  It cannot be applied to a variable font's default outlines
  while retaining `gvar`; a new variable font needs all masters precleaned
  consistently and a `varLib` rebuild.
- To skip both unions use `--set preclean=false --set postclean=false`; this
  avoids the merges but still does not guarantee point-compatible masters.

## 10. Citation

If you use InkGrow in academic work, cite the software and the paper draft:

```bibtex
@software{inkgrow2026,
  title  = {InkGrow: Ink-aware automatic bolding for Ming/Song and Hei/Sans typefaces},
  author = {InkGrow contributors},
  year   = {2026},
  url    = {https://github.com/RiyipuSipino/InkGrow},
  note   = {Version 0.2.1}
}
```

`CITATION.cff` is included for GitHub's “Cite this repository” button.

## 11. License

- Code: MIT (`LICENSE`).
- Documentation and paper: CC BY 4.0.
- No font is bundled.  Generated fonts follow the input font's license.
  See `NOTICE` and [`docs/OPEN_SOURCE.md`](docs/OPEN_SOURCE.md).
