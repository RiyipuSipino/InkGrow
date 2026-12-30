# Parameter reference

All lengths are expressed at a reference em of **2048 units**.  `font.py`
scales `k`, `max_offset`, `outer_min`, `outer_max`, `diag_extra` and
`na_extra` automatically to the input font's `unitsPerEm`.

## 1. Core growth

| Key | Default (ming-semibold) | Range | What it does |
|---|---:|---|---|
| `k` | 65 | 30–120 | Dead zone.  Strokes thinner than `k` are not grown. |
| `strength` | 1.1 | 0.3–2.0 | Growth factor: `e = strength * (half_width - k/2)`. |
| `max_offset` | 50 | 10–100 | Hard cap of outward movement per side. |
| `clearance_ratio` | 0.30 | 0.1–0.5 | Stop before the remaining gap falls below this fraction. |
| `continuity` | 0.55 | 0–1 | Blend split side segments toward the chain median. |
| `vertical_align` | true | on/off | Align a vertical stem's upper/lower segments at shared junctions; fixes 宋-like stem steps and narrow 撇 roots. |
| `vertical_uniform` | true (Ming) | on/off | Use one median offset along a slightly slanted near-vertical side (e.g. 鳥's 横折鉤). |
| `root_preserve` | true (Ming) | on/off | Conservative 撇-only root thickener: requires a long horizontal neighbour, a pointed 撇 tip (excludes 撇折), and a vertical-root pair; then moves only the horizontal-side root x outward. 捺 is untouched. |

**Tuning.**  Start with `k` and `strength`.  Increase `k` if hairlines start
to swell; decrease it if very thin strokes should also gain weight.

## 2. Grey brake (local over-ink control)

| Key | Default | What it does |
|---|---:|---|
| `gray_protect` | 0.75 | Maximum suppression at dark concave junctions. |
| `gray_lo` | 0.52 | Grey value where suppression starts. |
| `gray_hi` | 0.60 | Grey value where suppression is maximal. |
| `gray_sample_em` | 0.0 | Probe depth.  0 = on the outline; use 0 for modern fonts. |
| `gray_max_ink` | 1.3 | Width gate: edges wider than `1.3*k` ignore the grey brake. |
| `gray_force` | 0.58 | Threshold reserved for internal use; not used by the public presets. |

**Rule of thumb.**  Keep `gray_sample_em=0`.  Raise `gray_max_ink` if a thick
stem is still being shaved at a junction; lower it if a thin stroke near a
junction is not being corrected.

## 3. Structural controls

| Key | Default | What it does |
|---|---:|---|
| `stem_pair_boost` | true | Boost close parallel thick stems (tree/hemp-like components). |
| `stem_pair_gray` | 0.58 | Forced grey on paired stems. |
| `outer_ratio` | 0.12 | Extra on exterior vertical frame, as a fraction of its width. |
| `outer_min`, `outer_max` | 6, 12 | Clamp for `outer_ratio`. |
| `outer_h_ratio` | 0.0 | Horizontal share of the frame extra; 0 keeps horizontals unchanged. |
| `diag_extra` | −12 | Left-falling (撇) tip adjustment, length-scaled. |
| `diag_len_ref_em` | 0.55 | Reference length; shorter strokes receive less adjustment. |
| `na_extra` | 0 | Right-falling (捺) adjustment; 0 leaves it untouched. |
| `serif_tip_em` | 0.01 | Minimum serif-tip size to restore. |
| `serif_tip_max_group_em` | 0.06 | Maximum total length of the tip group; longer groups are stroke junctions, not serifs. |
| `serif_tip_ratio` | 0.5 | Fraction of the right serif tip to restore; 1.0 for Bold. |
| `diag_tip_taper` | true (Ming) | Set the free 撇 tip's side offsets to zero; Hei keeps it off. |
| `turn_tip_em` | 0.012 | Right apex shift for short 橫折撇 triangle tips; 0 disables. |
| `center_shift_ratio` | 0.4 | Redistribute each stroke pair's growth inward; outermost pair 30/70, center 50/50, total growth preserved. |

**Direction policy.**  The left-falling adjustment is applied only to the
**tip end** of an edge; the root is unchanged.  This avoids thinning the
junction while still tapering the tail.

### 3.1 Hei/Sans family

Hei/Sans is an independent family: horizontals are structural and must
participate in the grey check, and every sample receives a uniform mechanical
offset.

| Key | Hei/Sans presets | What it does |
|---|---|---|
| `hei_mode` | true | Enables the horizontal grey branch. |
| `hei_uniform_em` | per preset: −0.015, 0.001, 0.004, 0.007 | Fixed mechanical offset for every sample, both directions. Negative values shrink for Light. |
| `hei_target_em` | 0.034 (light), 0 otherwise | Minimum stroke width; protects thin strokes in `hei-light`. |
| `preclean` | true | Union overlapping source contours and normalize winding before offsetting. |
| `postclean` | true | Final pathops union after offsetting; set false to avoid the second merge. |
| `k` | 0.0 | Unused in Hei/Sans; no width law. |
| `strength` | 0.0 | Unused in Hei/Sans. |
| `max_offset` | 250 | Outer cap per side. |
| `max_offset_em` | 0.20 | Contour-offset cap. |
| `clearance_ratio` | 0.45 | Counter protection. |
| `gray_protect` / `gray_h_protect` | 0.60 | Vertical / horizontal grey brake strength. |
| `gray_lo`, `gray_hi` (and `_h`) | 0.52, 0.60 | Grey ramps. |
| `gray_floor` | 0.75 | Maximum fraction the grey brake may remove. |
| `clearance_gray_skip` | 0.60 | Above this grey, clearance is skipped (junction). |
| `outer_ratio` / `outer_h_ratio` | 0.0 | No frame exception. |
| `diag_extra` / `na_extra` | 0.0 | No terminal exception. |
| `stem_pair_boost` | false | No parallel-stem exemption. |

The vertical and horizontal grey checks are separate.  The offset is uniform:
every sample moves by the same amount, so there is no proportional growth and
no `k` threshold.

`preclean` is topology-changing: it merges overlapping contours and can change
the point count/order, so it cannot be used on a variable font's default
outlines while keeping `gvar`.  `postclean` is the analogous final union after
offsetting.  Setting both false avoids both unions, but does not guarantee a
point-compatible offset across masters.  See `docs/HEI.md`.

## 4. Experimental fields

These fields are not used by the public presets and are not covered by the
stability promise:

`middle_stem_policy`, `ma_gray_boost`, `gray_hband_mask`, `density_protect`,
`frame_extra`, `bbox_extra`, `inner_extra`, `vertical_gray_q`,
`latin_*`, `entry_flare*`, `segment_extra`, `maru_pie_extra`.

## 5. Config schema

```json
{
  "name": "ming-semibold",
  "weight": 600,
  "rename": true,
  "params": {
    "k": 65.0,
    "strength": 1.1,
    "gray_max_ink": 1.3,
    "outer_ratio": 0.12,
    "diag_extra": -12.0
  }
}
```

`params` is passed to `BoldParams`; omitted fields take their dataclass
defaults.  `weight` sets `OS/2.usWeightClass` and PANOSE `bWeight`.
`rename` toggles the Bold-style name rewrite.

## 6. CLI overrides

```bash
inkgrow build Input.ttf -o Out.ttf --preset ming-semibold \
    --set strength=1.20 --set outer_ratio=0.10
```

`--set` accepts `true/false`, integers, floats and strings.

## 7. Parameter sensitivity

| Change | Likely effect |
|---|---|
| ↑ `strength` | Heavier overall, more risk at tight counters |
| ↑ `k` | Fewer thin strokes grow, more contrast |
| ↑ `gray_protect` | Cleaner junctions, lighter stems |
| ↑ `gray_max_ink` | More thick stems protected from the grey brake |
| ↑ `outer_ratio` | Stronger frame, more contrast against inner strokes |
| More negative `diag_extra` | Sharper/thinner 撇 tail |
| `na_extra > 0` | Restores 捺 body, may look heavy |
