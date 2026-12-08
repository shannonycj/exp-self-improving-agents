# Migration record

On 2026-12-08, the experiment working tree from the local
`recursive-self-improvement` repository was copied into
[`shannonycj/exp-self-improving-agents`](https://github.com/shannonycj/exp-self-improving-agents)
to record the work on GitHub. The destination's initial commit is retained.
The source repository and its local artifacts were left intact.

## Current publication scope

After the initial code-and-summary migration, the owner explicitly requested
publication of the data, database, agent traces, and logs. The follow-up copies
all 15 files in `data/` and all 273 files in `runs/`, totaling 127.35 MiB before
compression. See the [asset inventory](assets.md) and its
[per-file hashes](assets_inventory.json). These assets are stored in regular Git.
Credentials remain excluded. The source checkout is still unchanged.

## Provenance and scope

The source HEAD was `06b059d` (`phase 1 done`). The migration also includes the
working-tree changes beyond that commit: Phase 2 and Phase 3 implementations,
their tests and protocols, reflection prompts, challenger snapshots, and study
notes. These are recorded together as a migration snapshot; they do not pretend
to preserve the original sequence of development commits.

Copied material includes all root Python modules, offline tests, Markdown harness
files under `plugins/`, protocol schemas, curated result summaries, study notes
and their SVG figure, and the output-free trace-inspection notebook. The original
`.notes/improve_experiment_plan.md` is published as
[`experiment_plan.md`](experiment_plan.md). Its phase descriptions are historical
plans; use the protocol index and recorded results to determine completion.

Documentation and project metadata were updated for the destination. Explicit
module discovery was added to `pyproject.toml` because the source's implicit
flat-layout discovery prevented editable installation. Experiment code and
historical prompt contents were preserved.

`.gitattributes` disables automatic line-ending conversion so the original mixed
LF/CRLF files retain their exact bytes in Git and after checkout. This matters
because the experiment protocols record content hashes.

## Initial exclusions and subsequent asset publication

- Source Git history and repository internals. A curated working-tree snapshot
  avoids importing historical blobs that have not been reviewed for publication.
- `data/` and `runs/` were excluded from the initial commit. The follow-up
  publication adds their complete original contents, including questions,
  reference SQL, the database, schema metadata, traces, raw model responses,
  proposals, manifests, and transition packages.
- `config/.env` and all real credentials. The checked-in example contains
  placeholders only; no credential file was copied.
- Python caches, environments, test caches, and editor configuration.

The compact summaries under `experiment_protocol/` remain useful indexes to
the now-versioned original evidence. The Phase 3 summary extracts aggregate
metrics, usage, and provenance hashes from the retrospective reports; the
complete reports and their per-case content are now also available under `runs/`.

## Reproduction boundary

A fresh clone includes the archived data and run evidence and supports offline
tests after dependency installation. Model-backed reproduction uses the exact
corpus described by `experiment_protocol/dataset_manifest.json`, the included
`data/bird-financial/schema.yaml` and `data/sqlite_dbs/financial.sqlite`, and a
locally configured API key.

Historical method comparisons can use the included traces, selections, and
proposals under `runs/`. In particular, Phase 3 retrospective source preparation
reconstructs bsl77 v2 from the included `runs/bsl77/v0/proposal.json` and
`runs/bsl77/v1/proposal.json`. Paths in older manifests or reports may refer to
the original checkout and are retained as provenance; invoke analysis commands
with paths relative to the new checkout. Credentials were not copied.

At migration, Phase 0, Phase 1, Phase 2, its refinement, and Phase 3 retrospective
results were present. No prospective Phase 3 confirmation artifacts were present
in the inspected source; its commands and acceptance rule remain a planned
follow-up, not a completed positive result. Migration itself made no model calls.
