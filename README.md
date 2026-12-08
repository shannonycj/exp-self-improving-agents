# Experiments on Self-Improving Agents

This repository records our experiments in improving an agent's harness while
holding its foundation model fixed at `deepseek-v4-flash`. The current task is
BIRD-style Text-to-SQL: generate a query, compare its execution result with a
reference query, reflect on the failures, and evaluate an edited harness.

The editable surface is deliberately small: one system prompt and the descriptions
of four fixed database tools. The model weights, tool implementations, and SQL
evaluator stay fixed. The improvement procedure is implemented by the experiment
code; the agent does not rewrite that procedure itself.

Code, tests, prompts, immutable harness snapshots, protocols, reports, research
notes, benchmark data, the SQLite database, and complete experiment evidence
are versioned here. This includes agent traces, model responses, proposals, and
run logs. Credentials remain local only. See the [asset inventory](docs/assets.md)
for sizes and the [migration record](docs/migration.md) for provenance.

## Study materials

The [8 December study material pack](docs/research-materials-2026-12-08/README.md)
connects the SBS, AppWorld, Trace2Skill, SkillX, and Text-to-SQL work. It includes
the introduction, methodology, results, learnings, source snapshots, reusable
data tables, and five PNG/SVG figures. Published-paper findings are kept separate
from our experiment results.

## Recorded findings and current status

All formal comparisons use the same curated 77-question `financial` corpus.
These are closed-corpus optimization results, not estimates of performance on
unseen questions or databases. Temperature zero still showed run variance.

| Experiment | Recorded result | Interpretation |
| --- | --- | --- |
| [Phase 0: repeatability](experiment_protocol/phase0_decision_log.md) | Identical initial harness: 45/77 and 46/77; nine per-question outcomes differed. | Small gains need replication. |
| [Phase 1: failure selection](experiment_protocol/phase1_decision_log.md) | First-20: 64/77; random: 60, 64, 64; diverse: 59, 66, 64; stratified: 59. | Representative selection did not reliably beat first-20. Random seed 29, 20 cases became the working default after observing results. |
| [Phase 2: MapReduce reflection](experiment_protocol/phase2_decision_log.md) | Single-call M0: 64/77; all-failures MapReduce M3: 63/77, with 2.81 times the reflection tokens. | Broader evidence coverage and complementary successes, with no demonstrated accuracy advantage. |
| [Phase 2 refinement](experiment_protocol/phase2_refinement_protocol.md#frozen-result) | M3r: 55/77. | Negative result; do not promote this harness. |
| [Phase 3: historical evidence](experiment_protocol/phase3_protocol.md#retrospective-result) | From a 71/77 incumbent: H0 69/77, H1 66/77, H2 65/77, H3 69/77. | No arm beat the incumbent. H3 reduced regressions relative to H0 but cost more; prospective confirmation remains pending in the migrated record. |

The [experiment plan](docs/experiment_plan.md) explains the hypotheses and later
planned work. The [protocol index](experiment_protocol/README.md) separates frozen
designs, observed results, and outstanding confirmation. Historical dates in the
reports are retained from the source; migration did not rerun the experiments.

## Setup

Use Python 3.12 or newer. From the repository root:

```powershell
conda activate deepagents
python -m pip install -e ".[dev]"
python -m pytest
```

The editable installation keeps the scripts alongside their checked-in prompt
and protocol assets. On the original Windows machine, the existing interpreter
is `D:\anaconda\envs\deepagents\python.exe` if Conda is unavailable on `PATH`.
Offline tests mock model calls and use temporary SQLite fixtures; they need
neither benchmark files nor credentials and consume no model API credits.

Before running a model-backed experiment, copy the credential template and fill
in the ignored local file:

```powershell
Copy-Item config/.env.example config/.env
```

`llm.py` reads `DEEPSEEK_API_KEY` and `DEEPSEEK_BASE_URL` from the environment or
`config/.env`. Never put a real key in the example file. Model-backed commands
consume API credits.

## Included benchmark and experiment evidence

The exact curated corpus, database, and schema metadata are included in the
repository, preserving their original bytes:

```text
data/
├── dev.json                     Curated 77-question JSON array
├── bird-financial/schema.yaml   Schema and column-meaning metadata
└── sqlite_dbs/financial.sqlite  Read-only benchmark database
```

[`dataset_manifest.json`](experiment_protocol/dataset_manifest.json) records
only the corpus hash, ordered IDs, count, and database ID. Evaluation checks all
of these before applying `--limit` or making a model call. A download of the full
BIRD development set is not a replacement for the frozen curated file.

The historical `runs/<tag>/...` artifacts are also included, along with selection
records, reflection proposals, map/reducer responses, treatment manifests, and
paired reports. A normal Git clone retrieves these files and the database; Git
LFS is not required. See the [asset inventory](docs/assets.md) for sizes, hashes,
and the reproduction boundary. Model-backed reruns still require your own key.

## Run, reflect, and compare

Choose a new tag to start from canonical `plugins/v0/`:

```powershell
python experiment.py --tag my-baseline --limit 5
python improve.py runs/my-baseline/v0/traces.jsonl
```

`--limit 5` evaluates five questions, not five rounds. The reflection command
prints a proposal. Inspect it for benchmark-specific instructions before saving
the next immutable harness snapshot:

```powershell
python improve.py runs/my-baseline/v0/traces.jsonl --commit
python experiment.py --tag my-baseline --version 1 --limit 5
```

Here `--commit` saves `plugins/my-baseline/v1/`; it does not invoke Git. The
canonical harness and earlier snapshots remain unchanged. Reflection may edit
only `system_prompt.md` and the four tool descriptions beneath `tools/`.

For full-corpus comparisons, omit `--limit` and compare complete evaluations:

```powershell
python experiment.py --tag my-baseline --version 0
python experiment.py --tag my-baseline --version 1
python compare_traces.py runs/my-baseline/v0/traces.jsonl runs/my-baseline/v1/traces.jsonl --output runs/my-baseline/v1/validation_report.json
```

Paired reporting counts stable-correct cases, regressions, recoveries, and
stable-wrong cases, and reports an exact McNemar p-value. It rejects incomplete
development-prefix runs as full-corpus comparisons.

The original automated improvement loop is also available:

```powershell
python loop.py --tag my-loop --iterations 3 --limit 20 --commit
```

Add `--resume` after interruption. In resume mode, `--iterations` is the total
target number of evaluated versions. Without `--commit`, the loop evaluates the
latest version, writes one proposal, and stops. Controlled method comparisons
use the dedicated phase protocols and isolated challenger tags instead.

Tags contain letters, numbers, `.`, `_`, and `-`, begin with an alphanumeric
character, and cannot be version names such as `v2` or filesystem paths.

## Repository map

| Location | Purpose |
| --- | --- |
| `llm.py`, `text_to_sql.py` | Fixed model configuration and agent construction |
| `harness.py`, `plugins/` | Four fixed read-only tools and versioned prompts/descriptions |
| `evaluation.py`, `experiment.py`, `compare_traces.py` | Execution evaluation, trace capture, and paired comparisons |
| `improve.py`, `failure_selection.py`, `loop.py` | Ordinary reflection, evidence selection, and repeated improvement |
| `phase1.py`, `phase2.py`, `phase3.py` | Controlled selection, MapReduce, and historical-evidence treatments |
| `map_reduce_reflection.py`, `refined_map_reduce.py`, `historical_reflection.py` | Structured map/reducer workflows and validation |
| `history_transition.py`, `candidate_regression.py` | Historical evidence and correct-intermediate/wrong-final diagnostics |
| [experiment_protocol/](experiment_protocol/README.md) | Frozen schemas, protocols, decisions, and curated result reports |
| [docs/](docs/migration.md) | Migration provenance and the original research plan |
| [study/](study/README.md) | Literature notes and the living textbook |
| `tests/` | Offline regression tests |
| `data/`, `runs/` | Versioned benchmark inputs, database, and complete experiment evidence |
| `config/.env` | Ignored local credentials |

## Publication rules

- Publish experiment inputs and evidence alongside the code: benchmark questions,
  reference SQL, schema metadata, database, agent traces, raw model responses,
  proposals, reports, and logs. Keep archived evidence immutable.
- Keep credentials out of Git. Scan new traces and logs for secrets before
  publishing them; `config/.env` and real keys remain excluded.
- Inspect staged changes before every push. Ignore rules do not remove files
  that are already tracked, and notebooks must have empty outputs.
- Treat historical harnesses as experiment artifacts, not approved defaults.
  Do not add question-specific reference answers to harness files.
