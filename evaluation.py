"""Execution-based evaluation for Text-to-SQL traces."""

from __future__ import annotations

import math
import sqlite3
from collections import Counter
from pathlib import Path
from typing import Any


def _run_sql(db_path: Path, sql: str) -> list[tuple[Any, ...]]:
    statement = sql.strip().rstrip(";").strip()
    first_token = statement.split(None, 1)[0].upper() if statement else ""
    if first_token not in {"SELECT", "WITH"} or ";" in statement:
        raise ValueError("Only one read-only SELECT query is allowed")
    uri = db_path.resolve().as_uri() + "?mode=ro"
    with sqlite3.connect(uri, uri=True) as connection:
        return connection.execute(statement).fetchall()


def _value_key(value: Any) -> tuple[str, Any]:
    if isinstance(value, float):
        if math.isnan(value):
            return ("float", "nan")
        return ("float", round(value, 6))
    if isinstance(value, bytes):
        return ("bytes", value.hex())
    return (type(value).__name__, value)


def _row_bag(rows: list[tuple[Any, ...]]) -> Counter[tuple[tuple[str, Any], ...]]:
    return Counter(tuple(_value_key(value) for value in row) for row in rows)


def evaluate_sql(predicted_sql: str | None, reference_sql: str, db_path: Path) -> dict[str, Any]:
    """Compare SQL by its result multiset, not by query text."""
    if not predicted_sql:
        return {"correct": False, "reason": "no_valid_sql"}
    try:
        predicted_rows = _run_sql(db_path, predicted_sql)
    except (sqlite3.Error, ValueError) as exc:
        return {"correct": False, "reason": "predicted_sql_error", "error": str(exc)}
    try:
        reference_rows = _run_sql(db_path, reference_sql)
    except (sqlite3.Error, ValueError) as exc:
        return {"correct": False, "reason": "reference_sql_error", "error": str(exc)}
    correct = _row_bag(predicted_rows) == _row_bag(reference_rows)
    return {
        "correct": correct,
        "reason": "result_match" if correct else "result_mismatch",
        "predicted_row_count": len(predicted_rows),
        "reference_row_count": len(reference_rows),
    }


def append_evaluation(trace: dict[str, Any], db_path: Path) -> dict[str, Any]:
    """Append evaluation data to a completed agent trace."""
    trace["evaluation"] = evaluate_sql(
        trace.get("predicted_sql"), trace["reference_sql"], db_path
    )
    return trace
