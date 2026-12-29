# Method

## 1. Problem

Given a static Ming/Song Regular weight, produce a heavier weight **without
redrawing the skeleton**.  The method moves the existing outline outward by a
locally varying amount.  The hard constraints are:

1. thin hairlines must not become thick;
2. counters (字怀) must not close;
3. advances and layout must not move;
4. junctions must not become darker than the surrounding strokes;
5. at heavy weights, the outer frame should stay slightly heavier than the
   inner strokes, and a left-falling stroke should taper at its tip.

## 2. Ink measurement

The outline is sampled at a fixed arc-length interval.  At each sample `p`
with outward normal `n`, the local stroke width is estimated from a
boundary-local tangent disc:

```
r = EDT(p)
w = min(chord(p, n), 2r)
```

`EDT` is the Euclidean distance to the outline; `chord` is the distance to the
opposite outline along `n`.  The estimator is robust at corners because it
takes the smaller of the two measurements.  All lengths are in font units.

## 3. Growth law

For an edge sample with width `w`:

```
e = strength * max(0, w - k/2)
e = min(e, max_offset)
```

`k` is an ink dead zone.  A 52-unit horizontal at 2048 upem is below the
default 65-unit gate; a 110-unit stem is above it.  The growth is applied to
both sides of a stroke; the distance between the two sides therefore grows by
roughly `2e`.

### 3.1 Clearance

If the outward ray meets another ink boundary after a gap `g`, the offset is
capped at `clearance_ratio * g`.  This is the main counter-preservation
mechanism.

### 3.2 Continuity

A side that is split by a crossing produces several short edges.  Their raw
offsets can differ because the local ink changes at the junction.  A chain of
nearly collinear edges is collected and each edge is blended toward the chain
median with weight `continuity`.  This removes the “waist” at a crossing
without changing the stroke's skeleton.

## 4. Grey brake

A blurred coverage map `G` is sampled slightly inside the outline.  On a
straight edge `G ~ 0.5`; at a concave junction it rises toward 1.0.  Growth is
reduced by

```
gfac = 1 - gray_protect * smoothstep(gray_lo, gray_hi, G)
```

The grey brake is deliberately **local**: it is a function of the outline's own
neighbourhood, not of the number of horizontal strokes in the glyph.

### 4.1 Width gate

At heavy weights, a thick stem standing in a dark junction would be shaved by
the grey brake even though the stem itself is the load-bearing stroke.  The
gate

```
grey active  iff  w <= gray_max_ink * k  or  force_grey
```

leaves thick edges alone.  `force_grey` is set only by an explicit component
control (parallel stems), never by a raw grey threshold.

## 5. Structural controls

### 5.1 Parallel stems

Two near-vertical edges are paired into a stem when their x separation is
0.03–0.09 em and their y ranges overlap.  Two stems form a pair when their
centres are 0.08–0.14 em apart and the overlap is at least 45% of the longer
stem.  The sides of paired stems receive a forced grey value.  No glyph names
are used.

### 5.2 Exterior frame

White connected components are labelled.  The component touching the bitmap
border is exterior; the others are holes.  A frame side is an edge whose
outward probe is exterior white **and** whose inward probe (through the
stroke) is a hole.  Only parent contours (contours that contain another
contour) are eligible.  The extra is

```
extra = clamp(outer_ratio * 2 * half_width, outer_min, outer_max)
```

and is applied to vertical sides only (`outer_h_ratio=0`).  This keeps
horizontal strokes from becoming heavier.

### 5.3 Left/right falling strokes

For a diagonal edge, the direction is normalized to “downward”.  If the
horizontal component is negative (falling left, 撇), a negative adjustment is
applied to the **lower tip endpoint only**, scaled by edge length:

```
extra = diag_extra * min(1, length / (diag_len_ref_em * em))
tip.off += extra
```

The root endpoint is untouched.  Right-falling strokes (捺) use `na_extra=0`.
This is a **taper**, not a global thinning of all diagonals.

### 5.4 Serif tips

The right serif of a 横折 is a small triangular tip: a corner whose ink sector
is over 180° and whose contiguous tip group is at most `serif_tip_max_group_em`
(0.06 em) long.  The group is captured on the source outline; the offsetter
may rotate the short serif edge, so it must not be recomputed after
offsetting.  When the right vertical grows, the tip nodes are translated
right by
`min(max(serif_tip_em * em, serif_tip_ratio * e_v), 1.5 * e_v)`, but the
group's foot node stays on the vertical.  The underside edge then becomes a
shallow ledge from the moved tip into the stem.  (Moving the foot as well
and splitting the vertical instead leaves a steep bevel plus a small lip at
the join.)
`serif_tip_ratio` is 0.5 for SemiBold and 1.0 for Bold.  The group-length
limit keeps deep diagonal-stroke junctions (e.g. 农/衣 撇腹) from being
treated as serifs.

### 5.5 Hei/Sans mode

The current Hei model is a **uniform mechanical offset**:

```
e = hei_uniform_em * em
```

Every sample moves by the same amount; there is no width-proportional growth
and no `k` threshold.  The vertical and horizontal grey brakes are independent
(`gray_protect`, `gray_h_protect`), with a floor and clearance-junction bypass
to avoid the thick/thin inversion.

The uniform push follows the standard FreeType `FT_Outline_Embolden` semantics
[5]; pathops is used only for the boolean cleanup.  We do not claim a new
emboldening operator.  For a source with overlapping contours and mixed hole
winding (Source Han Sans VF is one), `preclean=True` unions the contours first;
LINE Seed, whose contours are already merged, needs no change.  The remaining
parameters are a matrix for manual selection (external `HeiUniform-Matrix`).

## 6. Assembly

The modified contours are offset with `pathops`, cleaned, and written back to
`glyf`.  Advance widths, `cmap`, layout tables and vertical metrics are copied.
Hinting is removed.  `OS/2.usWeightClass` and PANOSE `bWeight` are set from the
preset weight.  Composite glyphs are skipped and counted.

## 7. Determinism and complexity

The pipeline is deterministic.  For a glyph with `n` outline samples the cost
is dominated by the raster distance transform and the per-sample rays; the
implementation processes glyphs in batches with `multiprocessing`.  A 300-glyph
subset builds in a few seconds on a laptop; a 60k-glyph font takes tens of
minutes.

## 8. Failure modes

- **Tight counters**: clearance prevents closure but can leave the glyph
  lighter than requested.
- **Composite glyphs**: skipped, not decomposed.
- **Extreme taper**: a very large negative `diag_extra` shortens the visual
  tail even though the point position is unchanged; keep it moderate.
- **Unusual skeletons**: the structural rules are geometric and may not match
  a designer's intent for a specific rare glyph.
