# Phase 1 protocol: failure selection

Phase 1 changes only which 20 current failures are supplied to the unchanged
single-call reflection prompt. Every treatment uses the same frozen incumbent
trace, model, prompt, representation, editable-file allowlist, one reflection
call, and 20-case budget. Every materialized challenger is evaluated on all 77
questions. Actual token usage is recorded because equal case counts do not imply
identical input token counts.

Policies:

- S0 `first`: the existing first-20 control.
- S1 `random`: seeded uniform sampling without replacement.
- S2 `stratified`: greedy multi-label balancing over observable evaluation,
  SQL-structure, question-shape, and tool-use strata.
- S3 `diverse`: seeded farthest-first selection using question, predicted-SQL,
  stratum, and tool-pattern features.

Selection never reads reference SQL. Missing predicted SQL uses an `unknown`
stratum. Selected IDs, order, rationale, feature counts, source trace hash,
incumbent hash, prompt hash, usage, and failure status are persisted.

Use `phase0-baseline-a/v0` as the shared incumbent. Recommended treatments are
S0 and S2 once, plus S1 and S3 at seeds 11, 29, and 47. The commands below show
seed 11; repeat the S1 and S3 commands with seeds 29 and 47.
The complete predeclared matrix and content hashes are frozen in
`phase1_treatments.json`.

```powershell
python phase1.py propose runs/phase0-baseline-a/v0/traces.jsonl --output-dir runs/phase1/s0-first --treatment-id s0-first --policy first --seed 0
python phase1.py propose runs/phase0-baseline-a/v0/traces.jsonl --output-dir runs/phase1/s2-stratified-11 --treatment-id s2-stratified-11 --policy stratified --seed 11
python phase1.py propose runs/phase0-baseline-a/v0/traces.jsonl --output-dir runs/phase1/s1-random-11 --treatment-id s1-random-11 --policy random --seed 11
python phase1.py propose runs/phase0-baseline-a/v0/traces.jsonl --output-dir runs/phase1/s3-diverse-11 --treatment-id s3-diverse-11 --policy diverse --seed 11
```

These calls consume model credits. Each command writes `selection.json`,
`treatment_manifest.json`, and `proposal.json` without modifying a harness.

After inspecting a proposal, materialize it under its own tag and run the full
challenger evaluation:

```powershell
python phase1.py materialize runs/phase1/s0-first/proposal.json --tag phase1-s0-first --incumbent-tag phase0-baseline-a --incumbent-version 0
python experiment.py --tag phase1-s0-first --version 1
python phase1.py finalize --output-dir runs/phase1/s0-first --incumbent-trace runs/phase0-baseline-a/v0/traces.jsonl --challenger-trace runs/phase1-s0-first/v1/traces.jsonl
```

If materialization reports `effective_changes: false`, retain the no-op result
and do not attempt a `v1` evaluation for that treatment.

Use matching unique tags for the remaining treatments. Do not use the
`improve.py --commit` workflow for method comparison because it advances a
shared tag. Select the
default policy from paired full-corpus results, seed stability, and reflection
cost; treat a one-question gain as baseline noise unless it replicates.
