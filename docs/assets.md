# Experiment asset inventory

On 2026-12-08 the project owner expanded the publication scope to include the
benchmark assets and complete agent experiment evidence. These files were copied
from the original local `recursive-self-improvement` working tree and verified
against the source byte-for-byte. Credentials are still excluded.

## Measured size

Sizes below are uncompressed MiB (1 MiB = 1,048,576 bytes).

| Asset | Files | MiB |
| --- | ---: | ---: |
| SQLite benchmark database | 1 | 67.99 |
| Questions, schema, column descriptions, and other data metadata | 14 | 0.07 |
| Agent execution traces (`runs/**/*.jsonl`) | 29 | 50.43 |
| Run history, raw map/reducer responses, proposals, selections, manifests, and reports (`runs/**/*.json`) | 244 | 8.86 |
| **Total** | **288** | **127.35** |

`data/` totals 71,363,190 bytes (68.06 MiB). `runs/` totals 62,174,073 bytes
(59.29 MiB). The 29 trace files contain 2,207 JSONL records, including older
exploratory runs. There were no separate `.log` files in the source checkout;
the available execution and orchestration logs are the JSON/JSONL artifacts.
All of `runs/` is included, preserving both successful and failed attempts.

The largest file is `data/sqlite_dbs/financial.sqlite` at 71,294,976 bytes
(67.99 MiB). The largest trace is `runs/bsl/v0/traces.jsonl` at 3,057,786 bytes
(2.92 MiB). The largest run groups are `bsl` (13.51 MiB), `bsl77` (8.05 MiB),
and `phase3` (7.64 MiB).

[`assets_inventory.json`](assets_inventory.json) records every archived file's
relative path, original byte count, and SHA-256. It is a snapshot inventory;
update it when deliberately extending this archive.

## Storage decision

All current assets use regular Git. No file exceeds GitHub's 100 MiB per-file
limit, although the SQLite database exceeds its 50 MiB warning threshold.
This is a fixed 68 MiB benchmark database, so keeping it in the repository makes
the archived experiments available with a normal clone and avoids requiring
Git LFS. Reassess this choice before adding larger or frequently changing
database snapshots. See [GitHub's file limits](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github).

As a rough compression measurement, independently zlib-compressing the files
totaled 20.56 MiB for `data/` and 7.56 MiB for `runs/`. Actual Git pack and transfer
sizes differ because Git also performs delta compression.

`.gitattributes` preserves original line endings and exact bytes. This keeps the
frozen dataset and trace hashes meaningful. Trace contents, model responses,
historical absolute paths, and failed attempts are retained as original evidence.

## Reproduction and publication

The current curated 77-question corpus is `data/dev.json`; its schema metadata
and database are included. Older exploratory `bsl` traces used a different
106-question corpus, which is not present in the source and was not recreated.
Do not mix those runs with the frozen 77-question formal comparisons.

Historical selections, proposals, transition packages, and paired reports are
available under `runs/`, including the bsl77 proposals needed for Phase 3 source
reconstruction. Model-backed reruns require your own API key in the ignored
`config/.env` or environment. Offline checks and analysis of saved evidence do
not require API calls.

All copied assets were checked against seven known local credential values and
common private-key, API-token, bearer-token, and credential-in-URL patterns, with
no matches found. All JSON and JSONL files parsed successfully. Credentials,
local environment files, caches, and database sidecar files remain excluded.
Scan future trace/log additions before publishing them.
