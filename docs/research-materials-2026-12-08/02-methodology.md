# Methodology and experimental boundaries

## What changes in an agent

We use `agent = model + harness` as a working decomposition. The harness includes
instructions, tools, skills, memory, execution control, and interfaces. A learning
procedure takes execution evidence and produces a persistent harness change.
Evaluation must establish whether that change improves a later execution.

These experiments primarily change instructions and skills. They do not train
foundation-model weights. A provider alias is recorded as the operational model
identity; it is not proof that provider-side weights remained immutable.

## Method comparison

| Dimension | Trace2Skill in our work | SkillX in our work |
| --- | --- | --- |
| Persistent artifact | One target skill directory with consolidated instructions | A versioned library of plans and lower-level skills |
| Evidence use | Separate success/failure analysis; verified repairs where supported | Successful saved trajectories feed extraction in the released builder |
| Consolidation | Independent patches against a common seed, then hierarchical merge | Filtering, candidate clustering/merge, and library update across epochs |
| Execution integration | A known skill is made available to the executor; SBS force-loads it, AppWorld uses native loading | Retrieval registers up to eight files; the executor decides which to read |
| Main local question | Does refinement improve on the same initial skill? | Do library creation and another build epoch improve on a fresh no-skill control? |
| Main observed risks | Unsafe transfer of a local lesson; accumulated instruction overhead | Final-submission errors; overlapping retrieved skills; build cost |

These comparisons describe the local implementations, not an experimental
head-to-head under a common harness. [S05](05-sources.md#s05),
[S11](05-sources.md#s11), [S12](05-sources.md#s12)

## Trace2Skill

### Core mechanism

The method analyzes trajectories independently against a frozen initial skill.
Success analysis proposes reusable procedures; error analysis diagnoses a
failure and can validate a correction. The resulting patches are consolidated
through a merge hierarchy before application to a target skill directory.
The scientific questions are whether the lesson is supported, whether the merge
preserves its conditions, and whether the changed artifact transfers to new runs.
[Paper v5](https://arxiv.org/html/2603.25158v5)

```mermaid
flowchart LR
    A[Initial skill and registered tasks] --> B[Execute and retain trajectories]
    B --> C{Training outcome}
    C -->|success| D[Success analysis]
    C -->|failure| E[Error analysis and repair verification]
    D --> F[Independent proposals against the same initial skill]
    E --> F
    F --> G[Hierarchical consolidation]
    G --> H[Frozen candidate skill]
    H --> I[Fresh paired evaluation]
```

### SBS adaptation

The early SBS port used structured analytical findings and immutable evidence
receipts. Its initial repair verifier was narrower than executing an arbitrary
minimal code fix. The semantic-feedback study subsequently required fresh
isolated executor reruns and independent review for training repairs. The
machine-first study instead used machine checks alone for labels, routing, and
repair acceptance, reserving narrative review for final evaluation.
[S02](05-sources.md#s02), [S03](05-sources.md#s03), [S12](05-sources.md#s12)

In the definitions-only study, both seeds were force-loaded under the same
discovery name. The interface-only seed specified interface and evidence duties
without teaching the decomposition; the vetted seed supplied the centered
midpoint procedure. Accessible knowledge defined fields and undefined
denominators but omitted the rate/mix/contribution arithmetic. The same knowledge
snapshot was used in training and final execution. This created a learning
opportunity that the earlier formula-containing knowledge largely removed.
[S03](05-sources.md#s03)

Training used the standard synthetic level: 128 episodes split into two
64-case seed corpora. Final evaluation used 16 separately reserved worlds,
32 tasks, two trials, and six finished packages, giving 384 episodes. The
10-million-token per-episode allowance was a guardrail, not typical spending.
Two full interface acquisitions failed and remained absent from evaluation;
their failure is part of foundry reliability, not a zero-scoring executor arm.

### AppWorld adaptation

The solver uses DeepAgents with supervisor, API-researcher, and app-operator
roles. Failure analysts inspect registered training worlds and propose bounded
code corrections. A diagnosis is accepted only after a failing original and a
passing corrected replay in fresh worlds. Successes provide evidence-linked
procedures. Analysts propose edits against the same seed, followed by stable
hierarchical consolidation and deterministic skill validation.
[S05](05-sources.md#s05), [S07](05-sources.md#s07)

The challenge rounds used 64 training tasks from 36 scenarios and 100 evaluation
tasks from 100 different scenarios. Task and scenario overlap were both zero.
The test set was already known from earlier work, so it was not a new untouched
holdout. Official train/dev were not training inputs in these rounds.

The repaired comparisons share runtime corrections, including checkout timestamp
compatibility and replay-clock handling. Their results must remain separate from
the earlier runtime-confounded 67-to-64 comparison. Skill loading was available
to all roles but was not forced in every live episode. The local loading policy
therefore differs from the paper's simplified preload of a known target skill.
[S05](05-sources.md#s05), [S07](05-sources.md#s07)

## SkillX

### Library construction and use

SkillX separates reusable plans, functional procedures, and tool-level guidance.
The released pipeline filters successful trajectories, extracts candidates,
filters and merges them, updates a library, and can optionally expand the
trajectory pool. At inference a rewritten plan guides retrieval. This creates
two evaluation targets: library quality and the selection/loading of its entries.
[Pinned pipeline](https://github.com/zjunlp/SkillX/blob/b0047c848dbbcf019363d6d56eef8c558f69aefc/pipeline.py)

```mermaid
flowchart LR
    A[Saved training trajectories] --> B[Extract plans and lower-level skills]
    B --> C[Filter and merge candidates]
    C --> D[Versioned library]
    Q[New task] --> P[Retrieve plans and rewrite a pseudo-plan]
    P --> R[Retrieve relevant functional and atomic skills]
    D --> P
    D --> R
    R --> F[Register skill files with DeepAgents]
    F --> E[Agent decides which files to read and how to execute]
```

### Local rerun and deviations

The rerun pins upstream commit `b0047c848dbbcf019363d6d56eef8c558f69aefc` and
uses Qwen4-35B-A3B for extraction at temperature 0.9. Qwen3-Embedding-8B provides
4,096-dimensional normalized embeddings. Both epochs read the same saved
64 no-skill training trajectories, with 40 successful episodes. There is one
saved attempt per training task. Epoch 2 re-extracts skills and updates the
library while reusing the plans; it does not establish benefits from new
environment experience or exploratory task expansion.
[S10](05-sources.md#s10), [S11](05-sources.md#s11)

Evaluation holds the current Qwen route, runtime, prompts, tasks, and budgets
fixed across A/B/C. A has no skills; B uses epoch 1; C uses epoch 2. The
handwritten AppWorld skill is off. Retrieval registers up to eight full skill
files, which the agent may open through native loading. The pseudo-plan stays
in retrieval and is not itself injected into the solver prompt. This is an
integration of the released builder with our execution harness, not a reproduction
of the paper's one-time injection, models, training attempts, or test protocol.

The earlier pilot uses its own frozen setup and control. It is not pooled with
the rerun. The Trace2Skill Qwen seed result of 88/100 is also not a substitute
for the rerun's fresh 46/100 no-skill control: skill exposure and harness source
changed across those studies. [S09](05-sources.md#s09), [S11](05-sources.md#s11)

## Text-to-SQL harness study

The editable surface is exactly five files: a system prompt and descriptions
for `list_tables`, `list_columns_for_table`, `get_column_meaning`, and
`execute_sql`. Tool code and SQL evaluation are fixed; database access is
read-only. Tags and immutable snapshots keep each challenger separate.

The formal corpus is 77 curated questions on one financial database. It is
validated by exact file hash, ordered IDs, count, and database identity. Phase 0
measures baseline repeatability. Phase 1 varies failure selection. Phase 2 varies
single-call versus MapReduce reflection and records budget failures as such.
The refinement adds selective enactment and candidate-preservation controls.
Phase 3 holds its historical MapReduce architecture fixed while adding regression,
recovery, persistent-failure, and sampled stable-correct evidence.
[Q00–Q04](05-sources.md#text-to-sql-sources)

All 77 questions remain in evaluation and supply the closed-corpus history. An
external untouched corpus is required for a generalization claim. Phase 3's
71/77 incumbent also differs from Phase 2's 45/77 starting baseline; H-arm
scores must not be interpreted as a continuation of the M-arm curve.

## Outcome definitions

| Outcome | What it certifies | What it does not certify |
| --- | --- | --- |
| SBS machine success | The structured deliverable and deterministic report meet the implemented checks | Every sentence and table cell in the raw answer |
| SBS ready for use | A reviewed answer meets the study's substantive quality rule | A calibrated population error rate; independence across repeated worlds |
| AppWorld official success | All official state and completion checks pass | Unchecked recipient access or every semantic detail of a deliverable |
| AppWorld all non-answer checks passed | The official checks other than answer submission pass | Task success or a substitute official accuracy |
| SQL execution match | Predicted and reference query results agree under the evaluator | Generalization outside the corpus or unique semantic equivalence of SQL |
| Skill selected/read | An entry was exposed or opened in the trace | Correct application or causal responsibility for the task outcome |

## Statistics and resource accounting

AppWorld contrasts use paired outcomes and scenario bootstrap intervals with
10,000 draws and seed 41. One execution per task leaves run-to-run model
variation unmeasured. SBS uncertainty is clustered by world, not by every
repeated episode. SQL uses paired transitions and exact McNemar tests; two
temperature-zero baselines already differed on nine questions.

Keep acquisition, repair, indexing/retrieval, and final execution separate.
Recorded solver charges may omit retrieval and build costs. A missing charge
is unknown, not free; a token ratio is not a dollar-cost ratio. A budget stop
must be reported separately from an incorrect delivered answer. These rules
apply when interpreting results, not as authorization to launch new runs.
