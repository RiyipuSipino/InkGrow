# Contributing

Thanks for helping make InkGrow better.  This project is a font-engineering
tool; a good report is usually a specific glyph plus a parameter set.

## Before opening a PR

- Open an issue with the failing character, the input font's license and
  `unitsPerEm`, the exact command, and a before/after image.
- Do not upload a commercial or unlicensed font.  A single-glyph screenshot or
  an outline excerpt is enough.
- Run the tests:

```bash
python -m pip install -e ".[dev]"
pytest -q
```

## What a PR should contain

1. One focused change (for example: “root protection for left-falling
   strokes”).
2. The parameter/implementation change.
3. A before/after image for the affected characters.
4. The 300-character proof result (`counter loss = 0`, no advance mismatch).
5. An update to `docs/parameters.md` and `CHANGELOG.md` if a public parameter
   is added or changed.
6. No font binaries unless the font is OFL-compatible and the license file is
   included.

## Code style

- Python 3.10+; standard library plus the dependencies in `pyproject.toml`.
- Keep the per-glyph pipeline deterministic.
- New geometric controls must be documented with the failure mode they solve.
- Do not add glyph-name lists.  Controls must be geometric so that they work
  on an arbitrary Ming/Song family.

## Reporting a regression

Please include:

| Field | Example |
|---|---|
| Input font | `MyMing-Regular.ttf`, OFL 1.1, upem 1000 |
| Command | `inkgrow build ... --preset ming-semibold --set outer_ratio=0.12` |
| Character | 丸, 規 |
| Expected | 撇尾收細、撇根保留 |
| Actual | 撇根被削細 |
| Proof | attach a PNG |

## Review criteria

- Counters: no loss.
- Advances: unchanged.
- 300-character proof: no new regression.
- The change is geometric, not a per-character exception.
- The public parameter surface stays small and documented.
