"""Measure correct executed SQL candidates abandoned by an incorrect final answer."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from evaluation import evaluate_sql
from experiment_protocol import ROOT, sha256_file


def analyze_candidate_regressions(
    traces: list[dict[str, Any]],
    database_dir: Path,
) -> dict[str, Any]:
    """Return deterministic per-trace intermediate-candidate measurements."""
    erroneous = [
        trace
        for trace in traces
        if not bool(trace.get("evaluation", {}).get("correct"))
    ]
    cases = []
    for trace in erroneous:
        db_path = database_dir / f"{trace['db_id']}.sqlite"
        evaluations = []
        execute_index = 0
        for call in trace.get("tool_calls", []):
            if call.get("tool") != "execute_sql":
                continue
            execute_index += 1
            sql = call.get("args", {}).get("sql")
            evaluation = evaluate_sql(sql, trace["reference_sql"], db_path)
            evaluations.append(
                {
                    "execute_sql_index": execute_index,
                    "correct": evaluation["correct"],
                    "reason": evaluation["reason"],
                }
            )
        correct_indices = [
            item["execute_sql_index"] for item in evaluations if item["correct"]
        ]
        if correct_indices:
            cases.append(
                {
                    "question_id": trace["question_id"],
                    "correct_execute_sql_indices": correct_indices,
                    "execute_sql_call_count": execute_index,
                }
            )
    return {
        "schema_version": "candidate-regression-report-v1",
        "trace_count": len(traces),
        "erroneous_final_count": len(erroneous),
        "candidate_regression_count": len(cases),
        "candidate_regression_question_ids": [
            case["question_id"] for case in cases
        ],
        "cases": cases,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("trace", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    traces = [
        json.loads(line)
        for line in args.trace.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    report = analyze_candidate_regressions(
        traces,
        ROOT / "data" / "sqlite_dbs",
    )
    report["trace_sha256"] = sha256_file(args.trace)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
