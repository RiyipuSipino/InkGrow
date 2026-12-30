# Evaluation

## 1. Protocol

- **Input:** `ZhiyiSerif-Regular.ttf` (2048 upem, static TrueType, 60,955
  glyphs).  The public repository does not ship this font.
- **Test set:** 300 characters chosen to cover enclosures, radicals,
  complex/rare characters, traditional/simplified pairs and numerals.  The
  list and categories are in `docs/figures/manual300.png` and the evaluation
  CSV.
- **Versions:** `ming-light` (strength −0.55, weight 300), `ming-medium`
  (0.55, weight 500), `ming-semibold` (1.10, weight 600), `ming-bold`
  (1.50, weight 700).
- **Metrics:**
  - mean ink ratio: raster ink area after / before, at 256 ppem;
  - counter loss: glyphs where the number of holes decreases;
  - advance mismatch: glyphs where `hmtx` advance changes;
  - build errors and wall time for the 300-glyph subset (`--jobs 2`).

## 2. Results

| Version | Mean ink / Regular | Counter loss | Advance mismatch | Errors | Time (300 glyphs) |
|---|---:|---:|---:|---:|---:|
| `ming-light` | 0.9356 | 0 | 0 | 0 | — |
| `ming-medium` | 1.1574 | 0 | 0 | 0 | 18.6 s |
| `ming-semibold` | **1.3264** | **0** | **0** | **0** | 19.6 s |
| `ming-bold` | **1.4269** | **0** | **0** | **0** | 21.5 s |

The ink ratio is monotonic in strength.  No counter or advance regression was
observed across the 300 characters.

## 3. Manual proof

`docs/figures/manual300.png` is a 300-character proof rendered from the
`ming-semibold` output.  It is intended as an acceptance sheet: a human checks the
counters, the frame/inside contrast, the 撇 tails, the 捺 bodies and the
right serif tips before a release.

## 4. Qualitative checks

The design review focuses on five failure modes that are not captured by
counter counts:

1. **Frame vs inside**: the outer frame should read slightly heavier than the
   inner verticals, without the horizontal bars becoming heavier.
2. **Left-falling tail**: the tip should taper; the root should keep its
   weight.
3. **Right-falling body**: 捺 must not be thinned by the 撇 rule.
4. **Roots**: the base of a 木/本/末/未/來-type 撇 should not be shaved by a
   junction.
5. **Serif tip**: the right serif of 横折 should survive the vertical growth.

## 5. Reproduce

```bash
inkgrow build Input-Regular.ttf -o out/eval_light.ttf --preset ming-light --jobs 2
inkgrow build Input-Regular.ttf -o out/eval_medium.ttf --preset ming-medium --jobs 2
inkgrow build Input-Regular.ttf -o out/eval_semibold.ttf --preset ming-semibold --jobs 2
inkgrow build Input-Regular.ttf -o out/eval_bold.ttf --preset ming-bold --jobs 2
```

Then run the metric script in `examples/evaluate.py` (or use
`inkgrow inspect` for individual glyphs).

## 6. Limitations of this evaluation

- One typeface family; the method is geometric and is expected to transfer to
  other Ming/Song designs, but a multi-family study is future work.
- No human preference study; the proof sheet is a designer-in-the-loop check.
- Timing is hardware dependent.
- Composite glyphs are skipped; the 300-character CJK set contains none.
- The tool is deterministic; no random seeds are involved.

## 7. Hei/Sans evaluation and variable fonts

Hei/Sans is an independent family.  It uses a uniform mechanical offset with
independent vertical/horizontal grey and a `preclean` union for overlapping
contours.

300-character Source Han Sans results with the release presets:

| Preset | Mean ink / Regular | Counter loss | Advance mismatch | Errors |
|---|---:|---:|---:|---:|
| `hei-light` | 0.9417 | 0 | 0 | 0 |
| `hei-medium` | 1.2236 | 0 | 0 | 0 |
| `hei-semibold` | 1.3246 | 0 | 0 | 0 |
| `hei-bold` | 1.4325 | 0 | 0 | 0 |

The offsets and target-width settings are in README §3 and `docs/parameters.md`.
The contour audit and preclean rationale are in `docs/HEI.md`.

**Two separate limitations:**

1. **Unmerged contours** (static or variable) overlap and have mixed hole
   winding.  `preclean` fixes them; this is not a property of every variable
   font.  It is topology-changing: Source Han examples change contour counts
   (e.g. 正 5→1, 美 9→1) and point counts, so it cannot preserve `gvar`.
   `postclean` is the optional final union; disabling both avoids unions but
   still does not guarantee point-compatible masters.
2. **Variable axes** (`fvar`/`gvar`): modifying `glyf` without rebuilding
   `gvar` corrupts other instances.  InkGrow rejects a variable font and
   requires `instantiateVariableFont(font, {"wght": 400})` first.  Producing a
   variable bold needs a new master and a `varLib` rebuild, outside the current
   algorithm.
