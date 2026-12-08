# Repository Guidelines

## Repository Identity and Publication

This is `exp-self-improving-agents`, the GitHub record of experiments migrated
from the local `recursive-self-improvement` working tree. See `docs/migration.md`
for provenance and `experiment_protocol/README.md` for phase status. Preserve
historical snapshots and distinguish observed results from planned experiments.

Publish source, tests, prompts, protocols, reports, benchmark inputs, databases,
and the complete experiment evidence under `runs/`, including agent traces,
model responses, proposals, and logs. The owner explicitly requested publication
of these assets after the initial migration. Credentials remain excluded.
Never copy source Git history or stage credential files. Scan new traces/logs
for secrets and inspect staged changes before pushing. Clear notebook outputs
unless they are an explicitly reviewed research artifact. `config/.env.example`
must contain placeholders only; real configuration belongs in ignored
`config/.env`. Preserve archived evidence byte-for-byte and record asset hashes
in `docs/assets_inventory.json` when updating the archive. All current assets
use regular Git; reassess storage before adding larger or frequently changing
database files.

## Purpose and Architecture

This repository experiments with recursive self-improvement of an agent harness while holding `deepseek-v4-flash` fixed. The first task is BIRD-style Text-to-SQL. `text_to_sql.py` builds the LangChain agent; `harness.py` provides version management and four fixed tools; `evaluation.py` compares SQL execution results; `experiment.py` writes evaluated JSONL traces; `improve.py` reflects on failures; and `loop.py` repeats evaluation and improvement.

The canonical harness lives in `plugins/v0/`. A tagged experiment copies it to `plugins/<tag>/v0/`; accepted reflections create immutable `v1/`, `v2/`, and later snapshots. Reflection may change only `system_prompt.md` and four descriptions under `tools/`. Keep model configuration in `llm.py`, benchmark metadata in `data/bird-*/`, databases in `data/sqlite_dbs/`, tests in `tests/`, and versioned experiment evidence in `runs/`.

## Environment and Commands

Use the existing Conda environment:

```powershell
conda activate deepagents
python -m pip install -e ".[dev]"
python -m pytest
python experiment.py --tag baseline --limit 5
python improve.py runs/baseline/v0/traces.jsonl
python improve.py runs/baseline/v0/traces.jsonl --commit
python loop.py --tag baseline --iterations 3 --limit 20 --commit
```

If `conda` is unavailable, invoke `D:\anaconda\envs\deepagents\python.exe` directly on the original machine, or use another Python 3.12+ environment. Model-backed scripts consume API credits and require local data restoration; offline tests do not. Running `improve.py` without flags only prints a proposal; `--commit` saves the next immutable harness version and does not invoke Git. Use `pyproject.toml` as the dependency manifest.

## Coding and Testing

Follow PEP 8, four-space indentation, UTF-8, public API type hints, and `snake_case` names. Keep tool names exactly `list_tables`, `list_columns_for_table`, `get_column_meaning`, and `execute_sql`. Database access must remain read-only.

Use pytest with `test_*.py` files and `test_*` functions. Mock model/network calls; unit tests must not consume API credits. Prefer temporary SQLite fixtures over ignored benchmark data. Test invalid SQL, missing output, result mismatches, tag validation, snapshot immutability, and the reflection allowlist.

## Commits, Pull Requests, and Security

Use concise imperative Git commits, for example `Add harness snapshot versioning`. Pull requests should describe the hypothesis, tag, dataset slice, compared versions, before/after accuracy, and verification commands. Never commit `config/.env` or API keys. Benchmark inputs, databases, traces, and logs are intentionally published after credential review. Inspect reflection proposals before committing a new harness snapshot.
