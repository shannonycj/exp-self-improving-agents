# Experiment Plan: Evidence-Guided Harness Improvement

## Purpose

This plan evaluates how to improve the reflection stage of the recursive
self-improvement loop while keeping `deepseek-v4-flash`, the Text-to-SQL task,
the editable harness allowlist, and execution-based evaluation fixed.

The current reflection stage takes the first 20 failed traces and makes one LLM
call that directly proposes complete replacement harness files. This creates
three coupled risks:

1. The first 20 failures may not represent the full failure population.
2. A single reviewer may miss, conflate, or overfit failure modes.
3. Failure-only evidence cannot show which existing behavior a change must
   preserve, so a proposal may repair some cases while regressing others.

Existing `bsl77` runs demonstrate the third risk. From v2 to v3, four questions
recovered but ten regressed, reducing accuracy from 71/77 to 65/77. This
transition is a useful retrospective test case within the fixed corpus.

The experiments below separate sampling, orchestration, historical evidence,
trace representation, and commit policy. A later phase should not be treated as
validated merely because an earlier phase improved aggregate accuracy.

## Fixed Dataset Scope

All phases use the curated 77-question financial dataset in `data/dev.json`.
These are exactly the 77 ordered question IDs evaluated by the existing `bsl77`
runs. The original 106-question `bsl` corpus is out of scope: questions removed
during manual review must not be reintroduced for batching, reflection,
evaluation, or final reporting.

All 77 questions remain in the evaluation population. Reflection sees only the
case populations assigned by a treatment—for example, selected current failures
and, in later phases, selected historical transitions—but every challenger is
evaluated on all 77 questions. This keeps regression and recovery counts directly
comparable with the existing `bsl77` history and avoids weakening an already
small dataset through an internal holdout split.

This is intentionally a closed-corpus optimization experiment. Results measure
improvement and preservation on these 77 curated questions; they are not an
unbiased estimate of generalization to unseen BIRD questions or other databases.
Any future generalization claim requires a separate, independently curated
external dataset and is outside the scope of this plan.

## Research Questions

1. Does representative failure selection outperform the first-20 policy?
2. Does MapReduce reflection improve proposal quality beyond the benefit of
   simply showing the model more evidence or spending more tokens?
3. Do regression and recovery cases reduce harmful harness changes?
4. Which compact trace features help reflection without overwhelming the model?
5. Can a validation gate prevent harmful proposals from becoming new harness
   versions?

## Experimental Principles

- Keep the foundation model and editable harness surface fixed.
- Use only the 77 questions in `data/dev.json`, in their fixed order.
- Compare candidate harnesses on all 77 question IDs.
- Restrict reflection evidence according to the treatment, while evaluating
  every resulting challenger on the full corpus.
- Use paired per-question outcomes, not aggregate accuracy alone.
- Record call counts, tokens, latency, and estimated cost for every treatment.
- Use deterministic seeds and persist selected case IDs and batch membership.
- Treat temperature zero as low variance, not proof of determinism. Measure
  repeatability when budget permits.
- Preserve raw traces as audit artifacts. Derive reflection views rather than
  destructively replacing raw trace data.
- Do not commit a proposed harness during method comparison. Materialize each
  treatment as an isolated challenger derived from the same incumbent.
- Prefer a no-change result when evidence does not support a generalizable edit.

## Shared Measurements

Every phase should report the following where applicable:

- Full-corpus accuracy and net change from the incumbent.
- Paired transition counts: stable correct, regression, recovery, stable wrong.
- Regression rate among incumbent-correct questions.
- Recovery rate among incumbent-wrong questions.
- Accuracy by evaluation reason and task stratum.
- Proposal size: changed files, prompt characters, and rule count.
- Proposal churn: rules added, removed, reverted, or contradicted later.
- Reflection cost: model calls, input/output tokens, latency, and estimated spend.
- Repeatability across seeds or repeated evaluations.

For small paired samples, report the raw transition table and a paired bootstrap
confidence interval or an exact McNemar test. Do not interpret a one-question
gain as conclusive without replication.

---

## Phase 0: Experimental Foundation and Reproducibility

### Context

The current run history records version-level accuracy and proposal paths, while
the traces contain per-question outcomes. The canonical 77-question corpus is
known, but its identity is not yet enforced with a dataset fingerprint and
ordered question-ID manifest. Reflection budgets and a standard paired
comparison report are also undefined. Historical transitions may include
ordinary model variance rather than effects caused solely by harness changes.

### Incentive

Without a reproducible foundation, improvements in later phases could be caused
by changed question selection, ordering, model variance, or additional compute.
This phase prevents those confounders from being mistaken for better reflection.

### Objective

Freeze the curated 77-question dataset, create a repeatable experiment protocol,
and establish incumbent measurements against which all later reflection methods
can be compared.

### Design

1. Designate `data/dev.json` as the only dataset and verify that its 77 ordered
   question IDs match the existing `bsl77` traces.
2. Persist the dataset hash, ordered question IDs, question count, and database
   IDs. Fail fast if a future run receives a different corpus or ordering.
3. Use treatment-specific subsets only as reflection evidence. Evaluate the
   incumbent and every challenger on all 77 questions.
4. Evaluate the same incumbent at least twice if API budget permits. Measure
   per-question agreement in addition to accuracy.
5. Define two resource regimes:
   - equal-budget comparisons, with approximately equal input/output token and
     call budgets;
   - operational comparisons, where each method uses its intended real budget.
6. Define the proposal schema, run manifest, metric schema, and naming convention
   before running model-backed experiments.

### Implementation

- Add a read-only dataset manifest containing the `data/dev.json` hash, all 77
  ordered question IDs, the question count, and the `financial` database ID.
- Add a comparison utility that joins traces by stable question ID and emits the
  four paired outcome counts.
- Record model identity, temperature, harness hash, reflection prompt hash,
  dataset hash, selection policy, seed, batch membership, and token usage in a
  per-treatment manifest.
- Add tests for a dataset other than the fixed 77, changed ordering, duplicate or
  missing question IDs, and invalid comparisons between different corpora.
- Produce a baseline report and freeze it before Phase 1.

### Exit Criteria

- The same traces always produce the same paired comparison report.
- All experiment inputs and treatment assignments can be reconstructed from
  saved manifests.
- No question from the discarded portion of the original 106-question corpus is
  present in an experiment artifact.
- Baseline run-to-run variance is known or explicitly marked unmeasured.

---

## Phase 1: Failure Selection and Batch Construction

### Context

`improve.py` currently selects `failures[:20]`. Dataset order therefore controls
which evidence is reviewed, and later failures have zero probability of being
seen. Before testing multiple reviewers, the value of better evidence selection
must be isolated.

### Incentive

A cheap selection change may produce most of the benefit attributed to a more
complex MapReduce system. Measuring it independently avoids unnecessary
orchestration and establishes a stronger baseline.

### Objective

Determine whether random or stratified selection produces more broadly useful
proposals across the 77 questions than the first-20 policy at the same evidence
and model-call budget.

### Design

Compare these treatments using one reflection call and 20 failure cases each:

- **S0 — First 20:** current behavior.
- **S1 — Random 20:** uniformly sampled with several saved seeds.
- **S2 — Stratified 20:** balanced across observable strata.
- **S3 — Diverse 20:** selected to reduce near-duplicate SQL/task patterns.

Candidate strata include evaluation reason, aggregation, join count, temporal
logic, ranking, comparison, distinctness, output shape, SQL error, and tool-use
pattern. Database is not a useful stratum because all 77 questions use the same
`financial` database. Strata must be derived without exposing reference-answer
details beyond the evidence already supplied to reflection.

Each treatment starts from the same incumbent harness, uses the same reflection
prompt and output schema, and is evaluated on all 77 questions. Random and
diverse policies should be repeated across fixed seeds.

### Implementation

- Implement selection as a pure function over trace metadata with an explicit
  seed and requested sample size.
- Persist selected question IDs, selection rationale, and stratum counts.
- Add lightweight SQL feature extraction where reliable; retain an `unknown`
  category rather than guessing.
- Keep the existing reflection call unchanged except for the selected cases.
- Add unit tests for determinism, sample bounds, sparse strata, duplicate IDs,
  and fewer than 20 failures.

### Exit Criteria

- Select a default sampling policy based on full-corpus paired results, stability
  across seeds, and reflection cost.
- If no policy reliably beats first-20, retain the simpler policy but remove
  positional bias by using a documented deterministic sample.
- Freeze the selected policy for Phase 2.

---

## Phase 2: MapReduce Reflection over Current Failures

### Context

One reflection call must simultaneously diagnose multiple failures, determine
which patterns generalize, resolve conflicts, and author complete replacement
files. With larger evidence sets, this encourages omitted cases, tangled rules,
and prompt growth.

### Incentive

Independent map reviews can increase diagnostic coverage. A reducer can compare
support across batches, remove redundancy, and explicitly resolve conflicts.
However, MapReduce must be distinguished from merely spending more tokens or
showing the model more failures.

### Objective

Measure whether structured MapReduce reflection produces better and more stable
harness proposals than single-call reflection.

### Design

Use batches of approximately 8–12 cases, assigned deterministically using the
Phase 1 policy. Compare:

- **M0 — Single call, selected subset:** the Phase 1 winner.
- **M1 — Single call, expanded evidence:** as much evidence as fits the target
  context and budget.
- **M2 — MapReduce, equal total token budget:** several map reviews plus one
  constrained reducer.
- **M3 — MapReduce, operational budget:** all current failures batched and
  reviewed, followed by reduction.

Map reviewers must return atomic findings rather than complete harness files.
Each finding should contain:

- normalized failure mode;
- supporting case IDs and concise evidence;
- affected harness path;
- recommended decision rule;
- generality and confidence;
- likely benefit;
- regression risk;
- existing behavior that must be preserved.

The reducer receives the current editable harness and structured map findings.
It must cluster similar findings, count support by independent batch, identify
conflicts, reject benchmark-specific advice, prefer modifying an existing rule
over adding a duplicate, and finally emit complete replacement file contents.

### Implementation

- Define and validate strict JSON schemas for map findings, reducer decisions,
  and the final proposal.
- Save every map response and a reducer decision ledger containing accepted,
  merged, rejected, and conflicting findings.
- Parallelize map calls with bounded concurrency. Keep the reducer sequential so
  it sees all completed findings.
- Add retry and parse-failure behavior that is explicit in the manifest; never
  silently drop a failed batch.
- Add prompt-size and proposed-harness-size limits.
- Test deterministic batching, schema validation, duplicate merging, conflict
  reporting, partial map failure, and reducer no-op behavior with mocked models.

### Exit Criteria

- MapReduce improves paired full-corpus outcomes or materially reduces variance
  at an acceptable cost.
- Its benefit remains after controlling for evidence count and token budget.
- Reducer artifacts make every final edit traceable to supporting findings.
- If M2/M3 do not outperform M0/M1, do not add MapReduce to the main loop.

---

## Phase 3: Historical Transition-Aware Reflection

### Context

Current failures show what is broken now, but not what a previous change broke
or fixed. Historical traces allow each question to be classified across adjacent
versions as stable correct, regression, recovery, or stable wrong.

The `bsl77` v2 to v3 transition is an especially useful retrospective case:
accuracy fell from 71/77 to 65/77, with ten regressions and four recoveries.

### Incentive

Regression cases expose adversarial effects of prior proposals. Recovery cases
identify behavior worth preserving. Persistent failures indicate missing rules
that successive proposals have not resolved. These signals may make reflection
safer and less prone to oscillating instructions.

### Objective

Determine whether paired historical evidence reduces regressions and proposal
churn while retaining or improving recovery performance.

### Design

Construct four historical populations by joining traces on stable question ID:

- **Regressions:** correct in the previous version, wrong in the current version.
- **Recoveries:** wrong previously, correct currently.
- **Persistent failures:** wrong in the current and one or more prior versions.
- **Stable correct controls:** correct across versions, sampled only as
  preservation checks when budget permits.

For regression and recovery cases, provide paired records containing previous
and current predicted SQL, evaluation, compact action summaries, and the exact
editable-harness diff. Do not assert causality from a single transition when the
model itself may vary; label it an observed association unless reproduced.

Compare:

- **H0 — Current failures only:** winning method from Phase 2.
- **H1 — Failures plus regressions.**
- **H2 — Failures plus regressions and recoveries.**
- **H3 — Full transition-aware mix:** includes persistent failures and a bounded
  stable-correct preservation sample.

Historical categories should use dedicated batches so that rare regressions are
not crowded out by numerous current failures. The reducer should treat recovery
findings as preservation constraints and regression findings as high-priority
risk evidence.

### Implementation

- Add trace-indexing and adjacent-version comparison by question ID, guarded by
  the fixed 77-question dataset fingerprint and ordering.
- Save a version-by-question correctness matrix and derived transition tables.
- Add a harness diff to each historical review package.
- Extend map findings with transition class, proposed causal link, confidence,
  and preservation constraint.
- Extend the reducer ledger to show which recovery constraints and regression
  risks affected each accepted or rejected edit.
- First run a retrospective study rooted at `bsl77` v2: generate challengers from
  v2 and test whether transition-aware reflection avoids the known v3 decline.
- Then confirm prospectively on a fresh tag using the same fixed 77 questions.

### Exit Criteria

- Transition-aware reflection reduces the regression rate relative to H0.
- Any gain reproduces prospectively rather than only explaining old runs.
- The reducer can identify preservation constraints and link them to final edits.
- Historical evidence does not cause unacceptable context growth or prompt
  conservatism that prevents useful changes.

---

## Phase 4: Reflection-Oriented Trace Representation

### Context

Raw traces are designed for audit and debugging, not reflection. In the examined
runs, serialized messages average roughly 15–20 KB per case and tool calls about
4–5 KB, while the current reflection view omits messages but passes raw tool-call
records. Evaluation reports a result mismatch and row counts, but not how the
predicted and reference results differ.

### Incentive

A compact, semantically meaningful case representation may improve diagnosis
while lowering token cost. Changing batching and representation simultaneously
would obscure which change caused an observed improvement, so representation is
tested only after the reflection workflow is selected.

### Objective

Identify the smallest derived trace view that preserves enough evidence for
accurate, corpus-wide reflection.

### Design

Keep `traces.jsonl` lossless and derive `reflection_cases.jsonl`. Evaluate these
incremental representations with identical batches and prompts:

- **T0 — Current view:** question, evidence, predicted/reference SQL,
  evaluation, and raw tool calls.
- **T1 — Compact action view:** ordered tool name, normalized arguments,
  success, and bounded observation summary.
- **T2 — Compact actions plus SQL structure:** referenced tables/columns, joins,
  filters, grouping, aggregates, ordering, limit, and distinctness.
- **T3 — T2 plus result difference:** row/column counts, type signatures,
  bounded samples or hashes, and a concise difference summary.
- **T4 — T3 plus historical state:** correctness vector and harness diff for
  transition-aware batches.

Do not send unrestricted result rows. Bound samples, redact or hash values where
appropriate, and include truncation metadata. SQL feature extraction must fail
open to `unknown` without changing evaluation results.

### Implementation

- Define a versioned reflection-case schema with source trace and harness hashes.
- Build reflection cases deterministically from raw traces.
- Normalize repeated schema/tool observations and retain an ordered action
  timeline.
- Extend execution evaluation with bounded result metadata useful for diagnosis,
  without changing the correctness criterion.
- Add SQL structure extraction behind a clearly versioned parser or heuristic.
- Measure representation characters/tokens and construction time.
- Test truncation, serialization, result privacy bounds, parser failure, and
  round-trip links back to raw traces.

### Exit Criteria

- Select the least expensive representation whose validation performance is not
  meaningfully worse than richer alternatives.
- Every compact fact is traceable to a raw trace field or deterministic derived
  computation.
- The derived representation never replaces the raw audit artifact.

---

## Phase 5: Champion–Challenger Validation and Commit Policy

### Context

The current loop commits any non-empty effective proposal and immediately uses
the new snapshot as the next incumbent. A proposal is not required to beat its
parent, so regressions can compound across rounds. Aggregate accuracy can also
hide offsetting recoveries and regressions.

### Incentive

Improving proposal generation is insufficient if harmful proposals are still
automatically promoted. A validation gate converts recursive modification into
evidence-based model selection and makes no-op or rejection first-class outcomes.

### Objective

Define and validate a promotion policy that accepts beneficial harnesses,
rejects harmful ones, and records enough evidence to audit each decision.

### Design

For every proposal:

1. Materialize a challenger from the incumbent without advancing the canonical
   version.
2. Evaluate incumbent and challenger on all 77 fixed question IDs.
3. Compute paired transitions and stratum metrics.
4. Promote only when predefined gates pass.
5. Otherwise retain the incumbent and record the rejected challenger.

Initial gates to test:

- positive paired full-corpus improvement;
- recoveries exceed regressions by a minimum margin;
- no severe degradation in a sufficiently populated stratum;
- no excessive prompt growth or duplicated/conflicting rules;
- replication on a second run or confirmation slice when the observed margin is
  small relative to measured variance.

Compare several policies retrospectively and prospectively: accuracy-only,
net-paired-improvement, regression-constrained, and replication-required.
Predeclare thresholds before prospective runs rather than tuning them after
observing a candidate's 77-question result.

### Implementation

- Separate proposal materialization from immutable version promotion.
- Store challengers in run artifacts until accepted; do not overwrite or mutate
  prior snapshots.
- Add a machine-readable validation report with gate decisions and reasons.
- Record rejected proposals so later reflection can avoid repeating failed edits.
- Update the loop only after the policy is selected, preserving dry-run behavior
  and explicit `--commit` authorization.
- Test rejected promotion, ties, empty proposals, stale parents, repeated runs,
  interrupted validation, and immutable accepted snapshots.

### Exit Criteria

- The selected gate would have rejected known harmful historical transitions
  such as `bsl77` v2 to v3.
- Prospective runs show lower regression incidence without blocking most useful
  improvements.
- Every promoted version has an auditable paired 77-question evaluation report.

---

## Phase 6: Integrated Prospective Experiment

### Context

Phases 1–5 isolate individual design choices. Their interactions must be tested
in an end-to-end recursive loop before the new approach becomes the default.

### Incentive

A component that works in isolation may behave differently across repeated
rounds. Integrated testing reveals prompt growth, oscillation, cost escalation,
and selection bias that only appear over time.

### Objective

Compare the current improvement loop with the selected evidence-guided loop over
multiple prospective rounds.

### Design

Run at least two arms from the same canonical harness and fixed 77-question
dataset:

- **Control:** first-20, single-call reflection, current representation, current
  promotion behavior or a clearly documented safety-only gate.
- **Treatment:** selected sampling, reflection orchestration, historical batches,
  compact representation, and champion–challenger gate.

Use separate tags, the same ordered 77 questions, matched budgets where possible,
and a predeclared maximum number of rounds. Evaluate every incumbent and
challenger on the complete corpus. There is no internal final test slice; report
the closed-corpus limitation with the results.

Track accuracy trajectory, best-seen accuracy, accepted and rejected proposals,
regression/recovery transitions, harness length, rule churn, total model calls,
tokens, latency, and spend. Report both final-version and best-version results.

### Implementation

- Add an experiment configuration that fully specifies the treatment components
  and budgets.
- Make every intermediate artifact resumable and content-addressed or hashed.
- Keep map findings, reducer ledgers, challengers, validation reports, and
  promotion decisions under the corresponding run/version directory.
- Add an end-to-end mocked test for resume behavior across evaluation, mapping,
  reduction, challenger validation, rejection, and promotion.
- Update repository documentation only after the prospective comparison is
  complete.

### Exit Criteria

- The treatment improves performance on the fixed 77 questions or substantially
  reduces harmful regressions at a justified cost.
- Results are reproducible from saved manifests and artifacts.
- The chosen workflow, defaults, limitations, and cost profile are documented.
- If the treatment fails, retain the strongest validated component rather than
  adopting the full architecture.

## Recommended Execution Order

Run the phases sequentially:

1. Phase 0 — establish reproducibility and paired reporting.
2. Phase 1 — choose a sampling policy.
3. Phase 2 — evaluate MapReduce independently of history and representation.
4. Phase 3 — add transition-aware evidence.
5. Phase 4 — optimize the reflection representation.
6. Phase 5 — select a safe promotion policy.
7. Phase 6 — conduct the integrated prospective comparison.

The first implementation milestone should cover only Phase 0. No production
reflection behavior needs to change until its measurements and manifests are in
place.

## Expected Artifact Layout

```text
runs/<tag>/
├── experiment_manifest.json
├── dataset_manifest.json
├── history.json
└── v<N>/
    ├── traces.jsonl
    ├── reflection_cases.jsonl
    ├── batches.json
    ├── maps/
    │   └── batch_<id>.json
    ├── reducer_decision.json
    ├── proposal.json
    ├── challenger/
    └── validation_report.json
```

This layout is provisional. Each phase should add only the artifacts it needs,
and generated run data must remain ignored by Git.

## Decision Log Template

At the end of every phase, record:

- date and experiment tags;
- hypothesis and treatments;
- fixed and varied factors;
- fixed dataset identity, reflection selections, seeds, and budgets;
- primary and guardrail results;
- unexpected failures or confounders;
- decision: adopt, reject, or repeat;
- selected configuration for the next phase;
- remaining uncertainty.

This decision log is the handoff between phases and prevents later experiments
from silently changing assumptions established earlier.
