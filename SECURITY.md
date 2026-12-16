# Security policy

InkGrow processes local font files and never calls a network service.  The
main security boundary is therefore the **input font parser** (FontTools) and
the **output file path**.

## Supported versions

| Version | Supported |
|---|---|
| 0.1.x | yes |

## Reporting a vulnerability

Please do **not** open a public issue for a vulnerability.  Send a private
report to the maintainers listed in `CITATION.cff` with:

- affected version;
- a minimal input file or reproduction steps;
- impact assessment;
- whether the issue is in InkGrow, FontTools, NumPy, SciPy, pathops or Pillow.

We will acknowledge within 7 days and coordinate a fix and disclosure.

## Hardening recommendations

- Run the tool on fonts from trusted sources.
- Use a temporary output directory.
- Keep dependencies updated (`pip install -U -e ".[dev]"`).
- Do not run untrusted `--config` files; they are JSON and cannot execute code,
  but they can set extreme parameters that make a build very slow.
