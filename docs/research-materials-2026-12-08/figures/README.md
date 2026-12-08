# Reusable figures

Each figure is provided as a high-resolution PNG and an SVG with editable text.
The PNG is convenient for documents; use the SVG when adapting labels or styling.
Data come from the adjacent material pack's `results.csv`.

| Figure | Files | Reading note |
| --- | --- | --- |
| AppWorld Trace2Skill | [PNG](appworld-trace2skill.png), [SVG](appworld-trace2skill.svg) | Separate model panels; there is no matched Qwen no-skill control. |
| SBS machine-first | [PNG](sbs-machine-first.png), [SVG](sbs-machine-first.svg) | Machine-contract success; narrative review pending. Starting skill and repair depth differ across panels. |
| SkillX rerun and submission | [PNG](appworld-skillx.png), [SVG](appworld-skillx.svg) | Non-answer checks are diagnostic, not a replacement success rate. |
| SkillX pilot versus rerun | [PNG](skillx-pilot-versus-rerun.png), [SVG](skillx-pilot-versus-rerun.svg) | Different frozen setups; do not treat the scores as a single learning curve. |
| SQL reflection | [PNG](sql-reflection.png), [SVG](sql-reflection.svg) | Different incumbents in the two panels; all results are closed-corpus. |

Regenerate from the repository root with an environment containing matplotlib:

```powershell
python docs/research-materials-2026-12-08/build_figures.py
```

This command only renders saved measurements and makes no model or network calls.
Do not crop away a figure's metric, denominator, or interpretation note when
reusing it. Percent axes are consistent within comparisons; no cross-benchmark
ranking is implied.
