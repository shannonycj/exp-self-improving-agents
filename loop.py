"""Run repeated evaluate-reflect-version iterations."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from experiment import run_benchmark
from harness import ROOT, resolve_harness
from improve import commit_proposal, propose_changes


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tag", required=True, help="Experiment name")
    parser.add_argument("--iterations", type=int, default=3)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--dataset", type=Path, default=ROOT / "data" / "dev.json")
    parser.add_argument("--run-dir", type=Path, default=ROOT / "runs")
    parser.add_argument(
        "--resume",
        action="store_true",
        help=(
            "Continue an interrupted run, preserving completed traces; in resume "
            "mode --iterations is the total target number of evaluated versions"
        ),
    )
    parser.add_argument(
        "--commit",
        action="store_true",
        help="Save each improvement as the tag's next version (does not use Git)",
    )
    args = parser.parse_args()

    snapshot = resolve_harness(args.tag)
    tag_run_dir = args.run_dir / args.tag
    tag_run_dir.mkdir(parents=True, exist_ok=True)
    history_path = tag_run_dir / "history.json"
    history = []
    if history_path.exists():
        history = json.loads(history_path.read_text(encoding="utf-8"))

    completed_versions = {
        record.get("version")
        for record in history
        if record.get("tag") == args.tag and isinstance(record.get("version"), int)
    }
    rounds_left = args.iterations

    while rounds_left > 0:
        already_recorded = snapshot.version in completed_versions
        if args.resume:
            rounds_left = args.iterations - len(completed_versions)
            if rounds_left <= 0 and not already_recorded:
                break

        version_run_dir = tag_run_dir / snapshot.name
        trace_path = version_run_dir / "traces.jsonl"
        proposal_path = version_run_dir / "proposal.json"
        if already_recorded and args.resume:
            record = next(
                record
                for record in history
                if record.get("tag") == args.tag
                and record.get("version") == snapshot.version
            )
            if not proposal_path.exists():
                raise ValueError(
                    f"Cannot resume {args.tag}/{snapshot.name}: proposal is missing"
                )
            proposal = json.loads(proposal_path.read_text(encoding="utf-8"))
        else:
            metrics = run_benchmark(
                args.dataset,
                trace_path,
                snapshot,
                args.limit,
                resume=args.resume,
            )
            if args.resume and proposal_path.exists():
                proposal = json.loads(proposal_path.read_text(encoding="utf-8"))
            else:
                proposal = propose_changes(trace_path, snapshot)
                proposal_path.write_text(
                    json.dumps(proposal, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8",
                )
            record = {**metrics, "proposal": str(proposal_path)}
            history.append(record)
            completed_versions.add(snapshot.version)
            history_path.write_text(
                json.dumps(history, indent=2) + "\n", encoding="utf-8"
            )
        print(json.dumps(record, indent=2))

        if not args.commit or not proposal.get("changes"):
            break
        committed = commit_proposal(proposal, snapshot)
        if committed is None:
            break
        print(f"Committed harness {committed.tag}/{committed.name}")
        snapshot = committed
        if not args.resume:
            rounds_left -= 1


if __name__ == "__main__":
    main()
