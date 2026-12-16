# Changelog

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
