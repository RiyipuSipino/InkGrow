# Changelog

## 0.2.1 — 2026-12-30

Patch release; Hei/Sans is now a full, independent family.

### Added

- Hei/Sans weight family: `hei-light`, `hei-medium`, `hei-semibold` and
  `hei-bold`, each with a JSON config under `presets/hei-*.json`.
- Ming/Song weight family: `ming-light` (inward offsets, strength −0.55),
  `ming-medium`, `ming-semibold` and `ming-bold`.
- Hei Light protects thin strokes with a minimum target width while applying
  the inward uniform offset.
- `examples/evaluate.py --presets` now accepts any preset names.

### Changed

- Presets are namespaced by family: `ming-*` and `hei-*`.  The single-weight
  `hei` preset and the development-only preset aliases have been removed.
- The default CLI preset is `ming-semibold`.
- Documentation treats Ming/Song and Hei/Sans as two equal families.

## 0.2.0 — 2026-12-30

Second public release.

### Added

- Inward stroke-center redistribution (`center_shift_ratio`, 0.4 in the Ming
  presets): a paired stroke's growth is split toward the inside, 30/70 at the
  outermost pair and 50/50 at the center, with total growth preserved.
- Signed offsets, so Light weights can be built by shrinking; pathops cleanup
  is retried at smaller offsets and weight is kept when simplification fails.
- `vertical_align` and `vertical_uniform`: align a vertical stem's segments at
  shared junctions and use one median offset along a slanted near-vertical
  side.
- `root_preserve`: conservative 撇-only root thickener; 捺 is untouched.
- `turn_tip_em` and `diag_tip_taper`: sharpen the free 撇 tip while leaving
  撇折 folds alone.
- `serif_tip_max_group_em`: the tip group is snapshotted on the source outline
  and the detected tip nodes are translated while the foot stays on the stem.
- Hei/Sans mode is documented alongside Ming: uniform mechanical offset with
  independent vertical/horizontal grey brakes (`preclean`/`postclean` optional,
  hei default 0.015 em).

### Fixed

- Horizontal-turn (橫折) serif tips in 真-family and other glyphs with the same
  component: restore the >180° ink-sector gate and reject long 撇腹 junctions;
  the tip apex is no longer left behind, the stem is not split, and the bevel
  and small lip ("burr") after bolding are gone.
- Vertical stem steps on 东/车-style glyphs; false turn-tip shifts on 矢 middle
  撇; false taper on 撇折 glyphs.
- Dependency name in the README: `skia-pathops` (imported as `pathops`).

## 0.1.0 — 2026-12-13

Initial public release.

### Added

- InkGrow package: ink-width measurement, growth law, clearance, continuity.
- Grey brake and width gate for thick stems.
- Parallel-stem control (no glyph names).
- Exterior-frame boost, vertical-only by default.
- Left-falling (撇) tip taper with root preservation; right-falling (捺)
  untouched.
- Right serif-tip restoration.
- `medium`, `semibold`, `bold` presets; JSON config; CLI (`build`, `chars`,
  `inspect`).
- `hei` preset for Hei/Sans: uniform mechanical offset with separate vertical
  and horizontal grey brakes; the width law is not used.
- `preclean` option: pathops union of overlapping source contours and mixed
  hole winding (needed for Source Han Sans VF; no-op for merged fonts).
- `postclean` option (default true): final pathops union after offsetting; set
  false with `preclean=false` to skip both merges.  Not a guarantee of
  point-compatible variable masters.
- Automatic `unitsPerEm` scaling.
- Synthetic-font test suite (no external font needed).
- 300-character evaluation and manual proof sheet.

### Known limitations

- Composite glyphs are skipped, not decomposed.
- CFF/CFF2 and variable fonts are not supported.
- No human preference study yet.
- One typeface family in the reported evaluation.
- Hinting is removed from the output.
