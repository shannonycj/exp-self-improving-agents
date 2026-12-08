# Phase 3 retrospective transition-aware protocol

## Hypothesis

Historical regression and recovery evidence can reduce harmful harness changes
from a strong incumbent without suppressing all useful repairs. The experiment
is a fair counterfactual rooted at `bsl77/v2` (71/77). Proposal generation may
use only evidence available through v2. The observed v2→v3 decline to 65/77 is
reserved as an external retrospective comparator and is never included in map
prompts.

## Fixed source and architecture

The inaccessible historical plugin snapshot is deterministically reconstructed
from canonical `plugins/v0` plus the saved bsl77 v0 and v1 proposals. The
isolated source is `phase3-bsl77-v2-source/v0`, with harness SHA-256
`72507a13d458bcec2d47282d94934d87004093b6921ba78b7482f4d87aeccbfe`.

Every H arm uses the same M3-style architecture: dedicated batches of at most
eight cases, at most four concurrent maps, one sequential reducer, 32,000-token
completion ceilings, thinking and native JSON enabled, and no retries. The
failed M3r limits of six enacted decisions and 3,000 replacement characters are
not used. M0 remains an external Phase 2 accuracy reference rather than a
different internal architecture.

## Frozen historical populations

The adjacent history is bsl77 v1→v2. Previous trace SHA-256 is
`aeef64e0d6ff201c44d5941c2898a7b5cf06a2259b40bb01ac6f7cd1166362b3`;
current trace SHA-256 is
`ad1b067062b93aa2c72069e61623eec9549ca61301634ec6dd9efd927d9725d4`.

- Current v2 failures (6): 2, 14, 32, 45, 81, 84.
- Regressions (2): 32, 45.
- Recoveries (8): 30, 40, 44, 68, 75, 78, 85, 91.
- Persistent failures (4): 2, 14, 81, 84.
- Stable-correct controls (8, seed 29): 1, 5, 17, 34, 65, 79, 100, 104.

Historical cases contain paired predicted SQL, evaluations, compact ordered
action summaries, and the exact reconstructed v1→v2 editable-harness diff.
They are labelled as observed associations, not proven causal effects.

## Treatments

- H0: current failures only (one map plus reducer).
- H1: H0 plus a dedicated regression map.
- H2: H1 plus a dedicated recovery map.
- H3: H2 plus dedicated persistent-failure and stable-correct maps.

All proposals are inspected for benchmark leakage before materialization. Each
challenger is forked independently from the reconstructed v2 source and is
evaluated once on all 77 questions. Primary comparison is against v2. Report
accuracy, recoveries, regressions, regression rate among v2-correct cases,
exact McNemar p-value, proposal size, and reflection usage. Also compare with
actual v3 and M0 descriptively.

## Decision rule

Historical evidence is directionally successful when H1, H2, or H3 has a lower
regression rate than H0 without fewer net recoveries. Do not select a treatment
solely because it explains the known v3 decline. A retrospective winner must be
confirmed prospectively on a fresh history before adoption. If no historical
arm beats H0, stop Phase 3 and preserve the negative result.

## Model-backed proposal commands

Run the four commands independently. They may be completed before returning for
proposal review, but do not materialize any challenger until that review.

```powershell
python phase3.py propose --method h0 --previous-trace runs/bsl77/v1/traces.jsonl --current-trace runs/bsl77/v2/traces.jsonl --output-dir runs/phase3/h0-current
python phase3.py propose --method h1 --previous-trace runs/bsl77/v1/traces.jsonl --current-trace runs/bsl77/v2/traces.jsonl --output-dir runs/phase3/h1-regressions
python phase3.py propose --method h2 --previous-trace runs/bsl77/v1/traces.jsonl --current-trace runs/bsl77/v2/traces.jsonl --output-dir runs/phase3/h2-recoveries
python phase3.py propose --method h3 --previous-trace runs/bsl77/v1/traces.jsonl --current-trace runs/bsl77/v2/traces.jsonl --output-dir runs/phase3/h3-full
```

## Retrospective result

No arm beat the 71/77 v2 incumbent. H0 scored 69 with 6 regressions and 4
recoveries. H1 scored 66 (7/2), H2 scored 65 (8/2), and H3 scored 69 (4/2).
H3 therefore lowered regression rate from H0's 8.45% to 5.63% while keeping
the same net change of -2; direct H0 versus H3 was tied, with four uniquely
correct cases each (McNemar p = 1.0). H3 cost 158,290 reflection tokens versus
H0's 44,065. It also failed to preserve recovery-evidence cases 40 and 44 and
sampled stable control 100. This is a weak, costly directional signal, not an
adoption result. H1 and H2 are rejected.

## Prospective confirmation

The required confirmation is rooted at the newly generated H0 incumbent
`phase3-h0-current/v1` (69/77). Its previous state is reconstructed v2, so the
fresh transition contains 6 regressions, 4 recoveries, 2 persistent failures,
and 65 stable-correct cases. Compare only current-failures H0 with full-history
H3; all settings and prompts remain fixed.

- Current failures: 2, 12, 19, 26, 40, 44, 59, 84.
- Regressions: 12, 19, 26, 40, 44, 59.
- Recoveries: 14, 32, 45, 81.
- Persistent failures: 2, 84.
- Stable controls (seed 29): 1, 29, 33, 36, 73, 75, 87, 95.

```powershell
python phase3.py propose --method h0 --previous-trace runs/bsl77/v2/traces.jsonl --current-trace runs/phase3-h0-current/v1/traces.jsonl --incumbent-tag phase3-h0-current --incumbent-version 1 --previous-harness-tag phase3-bsl77-v2-source --previous-harness-version 0 --output-dir runs/phase3/prospective-h0
python phase3.py propose --method h3 --previous-trace runs/bsl77/v2/traces.jsonl --current-trace runs/phase3-h0-current/v1/traces.jsonl --incumbent-tag phase3-h0-current --incumbent-version 1 --previous-harness-tag phase3-bsl77-v2-source --previous-harness-version 0 --output-dir runs/phase3/prospective-h3
```

Adopt historical evidence only if prospective H3 has fewer regressions than
prospective H0, no worse net change, and does not regress any explicitly sampled
stable control or recovery-evidence case. Otherwise freeze Phase 3 as negative.
