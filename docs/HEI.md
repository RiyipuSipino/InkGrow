# Hei/Sans family and variable-font limitation

## 1. Hei/Sans model

Hei/Sans is an independent family, not a weight of Ming/Song.  It uses a
**uniform mechanical offset**, not the Ming/Song width law:

```text
e = hei_uniform_em * em      (per preset)
```

- Every sample moves outward (or inward, for `hei-light`) by the same amount;
  `k` and `strength` are unused.
- Vertical and horizontal strokes have independent boundary grey brakes.
- `clearance`, `gray_floor` and `clearance_gray_skip` limit over-ink and
  protect counters.
- No frame, diagonal-taper, serif-tip or parallel-stem exceptions.
- `preclean=True` runs a pathops union of overlapping source contours and
  normalizes winding before offsetting.

| Preset | `hei_uniform_em` | `hei_target_em` | Weight |
|---|---:|---:|---:|
| `hei-light` | −0.015 | 0.034 | 300 |
| `hei-medium` | 0.001 | 0 | 500 |
| `hei-semibold` | 0.004 | 0 | 600 |
| `hei-bold` | 0.007 | 0 | 700 |

`hei_target_em` is a minimum stroke width: in `hei-light`, thin strokes are
kept at that width while the rest of the outline moves inward, so shrinking
does not merge counters.

## 2. Source Han Sans VF vs LINE Seed

Contour audit:

| Font | Outer sign | Hole signs | Overlap |
|---|---|---|---|
| Source Han Sans VF | all −1 | mixed −1/+1 | large |
| LINE Seed TW | all −1 | all +1 | small/merged |

Source Han Sans is **not globally reversed**; its holes have mixed winding and
it contains overlapping contours.  LINE Seed is already merged and consistent.

300-character results with the release presets:

| Preset | Ink / Regular | Counter loss | Advance |
|---|---:|---:|---:|
| `hei-light` | 0.9417 | 0 | 0 |
| `hei-medium` | 1.2236 | 0 | 0 |
| `hei-semibold` | 1.3246 | 0 | 0 |
| `hei-bold` | 1.4325 | 0 | 0 |

The `preclean` pass fixes the thin short internal strokes that overlapping
contours otherwise leave behind; LINE Seed, being already merged, behaves
cleanly without a pre-union.

## 3. Why short internal strokes still cannot be made equal

A uniform offset adds the same amount to every stroke.  A 30-unit internal
stroke becomes 60 while an 80-unit main stem becomes 110; the absolute gap
remains.  A target-width rule can lift the short stroke, but it closes the
counter beside it (tested: 0.08–0.10 em target, 20–26/300 counter losses).
The real Source Han Sans Heavy is a separately designed master, not a uniform
offset of Regular.

## 4. Two separate issues: unmerged contours and variable axes

**Unmerged contours** are a glyph-construction issue, independent of whether
the font is static or variable.  Source Han Sans VF has many overlapping
contours and mixed hole winding; LINE Seed is already merged.  Both can be
handled by `preclean` (pathops union) before offsetting.  This is why the
report must not call the Source Han problem a general "variable font"
problem.

### 4.1 `preclean` is topology-changing

`preclean` is not a visual pass: it unions overlapping contours and rebuilds
the point structure.  Source Han Sans examples:

| Char | Contours before → after | Nodes before → after | Holes before → after |
|---|---:|---:|---:|
| 量 | 10 → 9 | 40 → 52 | 5 → 6 |
| 書 | 8 → 6 | 40 → 60 | 2 → 4 |
| 畫 | 10 → 9 | 44 → 68 | 3 → 6 |
| 正 | 5 → 1 | 20 → 20 | 1 → 0 |
| 美 | 9 → 1 | 56 → 64 | 3 → 0 |
| 見 | 6 → 4 | 54 → 47 | 5 → 3 |

So **overlapping strokes/contours are merged**, and contour count/point count
can change.  Some hole counts change as well; the 300-character run has
`counter loss = 0`, but topology is not identical to the source.

A `gvar` delta is indexed by point order.  Therefore `preclean` cannot be
applied to the default outlines of a variable font while retaining its
variation data: the point count/order no longer matches.  This is a direct
consequence of the topology change, not merely a missing `gvar` rebuild.

There is also a **post-offset** union: `postclean=True` (default) calls
`clean_path` after offsetting, both in Ming and Hei.  Setting `postclean=False`
skips that final union, and setting `preclean=False` skips the pre-union.
This is necessary but **not sufficient** for a variable master:

- Ming: generated Medium/SemiBold/Bold (on six sample characters, both clean
  flags off) had matching counts 79/82/94/28/56/45, but the Regular source had
  77/80/92/28/56/44.  The generated trio can match each other in this sample,
  but not the Regular by point count.
- Hei: with `preclean=False, postclean=False`, the six sample characters
  matched the Regular counts (10/8/10/5/9/6, nodes 40/40/44/20/56/54).

Thus `postclean=False` only avoids a union; it does **not** guarantee that the
offset result has a point-compatible structure across all masters.  A variable
family still needs a topology/point-count check across every glyph and a
`varLib` rebuild.

**Variable axes** are a separate limitation.  A variable TrueType font stores:

- the default outlines in `glyf`;
- per-axis deltas in `gvar`;
- axis information in `fvar`, and optionally metric deltas in `HVAR`/`MVAR`.

`build_bold` currently reads the default `glyf`, replaces those outlines, and
writes them back.  It does **not** rebuild `gvar` (or `HVAR`/`MVAR`).  The old
deltas would then be applied to new default outlines, producing wrong shapes at
non-default axes.  The output would look like a static font but would be a
broken variable font.

This applies to **any** variable font, including one with merged contours; it
is not caused by unmerged strokes.  If one wants to build a new variable font
whose masters are precleaned, `preclean` must be applied consistently to every
master and the masters must be checked for interpolation compatibility; the
original `gvar` cannot be reused.  The package rejects a direct `fvar` input:

```text
ValueError: variable font detected: InkGrow modifies static glyf outlines
and does not rebuild gvar/fvar. Instantiate a static instance first...
```

The supported workflow is to instantiate a static instance first:

```python
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

f = TTFont("SourceHanSans-VF.ttf")
f = instantiateVariableFont(f, {"wght": 400}, inplace=False)
f.save("SourceHanSans-Regular-static.ttf")
```

Then run InkGrow on the static TTF.  This is how the Source Han Sans tests
were produced.

To produce a **variable bold** font, one must add a new bold master and rebuild
the variation tables with `fontTools.varLib` (or an equivalent design-space
workflow).  That is outside InkGrow's current outline-offset operation.

## 5. Scope

- Static TrueType (`glyf`), simple glyphs; composites are skipped.
- CFF/CFF2 is not processed directly.
- A variable font is not processed directly; instantiate a static instance
  first.  A variable font with merged contours is no different here: the
  obstruction is `gvar`, not unmerged strokes.
- Unmerged contours (static or variable) are handled by `preclean`.
- Ming/Song and Hei/Sans are both release families with Light, Medium,
  SemiBold and Bold presets.
