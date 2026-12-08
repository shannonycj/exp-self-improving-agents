"""Versioned editable-harness loading and fixed Text-to-SQL tools."""

from __future__ import annotations

import json
import re
import shutil
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from langchain_core.tools import StructuredTool


ROOT = Path(__file__).resolve().parent
PLUGIN_DIR = ROOT / "plugins"
INITIAL_VERSION_DIR = PLUGIN_DIR / "v0"
TOOL_NAMES = (
    "list_tables",
    "list_columns_for_table",
    "get_column_meaning",
    "execute_sql",
)
HARNESS_FILES = (
    "system_prompt.md",
    *(f"tools/{name}.md" for name in TOOL_NAMES),
)
TAG_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
VERSION_PATTERN = re.compile(r"^v(\d+)$")


@dataclass(frozen=True)
class HarnessVersion:
    """One immutable harness snapshot within a named experiment."""

    tag: str
    version: int
    path: Path

    @property
    def name(self) -> str:
        return f"v{self.version}"

    def metadata(self) -> dict[str, str | int]:
        return {"tag": self.tag, "version": self.version, "path": str(self.path)}


def validate_tag(tag: str) -> str:
    """Validate a tag so it always maps to one direct child of plugins/."""
    if not TAG_PATTERN.fullmatch(tag) or VERSION_PATTERN.fullmatch(tag):
        raise ValueError(
            "Tag must start with an alphanumeric character, contain only letters, "
            "numbers, '.', '_' or '-', and must not look like a version (for example v2)."
        )
    return tag


def _validate_snapshot(path: Path) -> None:
    missing = [relative for relative in HARNESS_FILES if not (path / relative).is_file()]
    if missing:
        raise ValueError(f"Harness snapshot {path} is missing: {', '.join(missing)}")
    empty = [relative for relative in HARNESS_FILES if not (path / relative).read_text(encoding="utf-8").strip()]
    if empty:
        raise ValueError(f"Harness snapshot {path} has empty files: {', '.join(empty)}")


def initialize_experiment(tag: str, plugin_root: Path = PLUGIN_DIR) -> HarnessVersion:
    """Create plugins/<tag>/v0 from the canonical initial harness if needed."""
    validate_tag(tag)
    initial = plugin_root / "v0"
    _validate_snapshot(initial)
    tag_dir = plugin_root / tag
    first = tag_dir / "v0"
    if not tag_dir.exists():
        tag_dir.mkdir(parents=False)
        shutil.copytree(initial, first)
    elif not first.exists():
        raise ValueError(f"Experiment directory exists without v0: {tag_dir}")
    _validate_snapshot(first)
    return latest_harness(tag, plugin_root)


def fork_experiment(
    tag: str,
    incumbent: HarnessVersion,
    plugin_root: Path = PLUGIN_DIR,
) -> HarnessVersion:
    """Create a new isolated tag whose v0 is an exact incumbent copy."""
    validate_tag(tag)
    _validate_snapshot(incumbent.path)
    target = plugin_root / tag
    if target.exists():
        raise ValueError(f"Experiment tag already exists: {tag}")
    plugin_root.mkdir(parents=True, exist_ok=True)
    target.mkdir()
    try:
        first = target / "v0"
        shutil.copytree(incumbent.path, first)
        _validate_snapshot(first)
    except Exception:
        shutil.rmtree(target)
        raise
    return HarnessVersion(tag, 0, target / "v0")


def latest_harness(tag: str, plugin_root: Path = PLUGIN_DIR) -> HarnessVersion:
    """Resolve the highest numbered snapshot for a tag."""
    validate_tag(tag)
    tag_dir = plugin_root / tag
    versions = []
    if tag_dir.is_dir():
        for child in tag_dir.iterdir():
            match = VERSION_PATTERN.fullmatch(child.name)
            if child.is_dir() and match:
                versions.append((int(match.group(1)), child))
    if not versions:
        raise ValueError(f"No harness versions found for tag: {tag}")
    version, path = max(versions)
    _validate_snapshot(path)
    return HarnessVersion(tag, version, path)


def resolve_harness(
    tag: str, version: int | None = None, plugin_root: Path = PLUGIN_DIR
) -> HarnessVersion:
    """Initialize a tag and resolve either its latest or requested snapshot."""
    latest = initialize_experiment(tag, plugin_root)
    if version is None:
        return latest
    path = plugin_root / tag / f"v{version}"
    _validate_snapshot(path)
    return HarnessVersion(tag, version, path)


def load_harness_file(snapshot: HarnessVersion | Path, relative_path: str) -> str:
    """Load one non-empty editable component from a snapshot."""
    base = snapshot.path if isinstance(snapshot, HarnessVersion) else snapshot
    if relative_path not in HARNESS_FILES:
        raise ValueError(f"Not an editable harness file: {relative_path}")
    content = (base / relative_path).read_text(encoding="utf-8").strip()
    if not content:
        raise ValueError(f"Harness file is empty: {base / relative_path}")
    return content


def load_reflection_prompt(plugin_root: Path = PLUGIN_DIR) -> str:
    """Load the fixed meta-level prompt used to propose harness revisions."""
    path = plugin_root / "reflection_prompt.md"
    content = path.read_text(encoding="utf-8").strip()
    if not content:
        raise ValueError(f"Reflection prompt is empty: {path}")
    return content


@dataclass
class DatabaseHarness:
    """Read-only database/schema access with a tool-call audit trail."""

    db_path: Path
    schema_path: Path
    snapshot: HarnessVersion | None = None
    max_rows: int = 200
    calls: list[dict[str, Any]] = field(default_factory=list)

    def __post_init__(self) -> None:
        with self.schema_path.open(encoding="utf-8") as stream:
            schema = yaml.safe_load(stream)
        self._tables = {
            table["table_name"]: table for table in schema.get("tables", [])
        }
        if self.snapshot is None:
            _validate_snapshot(INITIAL_VERSION_DIR)

    @property
    def plugin_path(self) -> Path:
        return self.snapshot.path if self.snapshot else INITIAL_VERSION_DIR

    def _connect(self) -> sqlite3.Connection:
        uri = self.db_path.resolve().as_uri() + "?mode=ro"
        return sqlite3.connect(uri, uri=True)

    def list_tables(self) -> str:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT name FROM sqlite_master "
                "WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            ).fetchall()
        result = json.dumps([row[0] for row in rows])
        self.calls.append({"tool": "list_tables", "args": {}, "result": result})
        return result

    def list_columns_for_table(self, table_name: str) -> str:
        if table_name not in self._tables:
            result = json.dumps({"error": f"Unknown table: {table_name}"})
        else:
            with self._connect() as connection:
                rows = connection.execute(
                    "SELECT name, type, [notnull], pk FROM pragma_table_info(?)",
                    (table_name,),
                ).fetchall()
            result = json.dumps(
                [
                    {
                        "name": row[0],
                        "type": row[1],
                        "nullable": not bool(row[2]),
                        "primary_key": bool(row[3]),
                    }
                    for row in rows
                ]
            )
        self.calls.append(
            {
                "tool": "list_columns_for_table",
                "args": {"table_name": table_name},
                "result": result,
            }
        )
        return result

    def get_column_meaning(self, table_name: str, column_name: str) -> str:
        table = self._tables.get(table_name)
        column = next(
            (item for item in (table or {}).get("columns", []) if item["name"] == column_name),
            None,
        )
        if column is None:
            payload: dict[str, Any] = {
                "error": f"Unknown column: {table_name}.{column_name}"
            }
        else:
            payload = {
                key: column[key]
                for key in ("name", "type", "description", "value_description", "examples")
                if key in column
            }
        result = json.dumps(payload, ensure_ascii=False, default=str)
        self.calls.append(
            {
                "tool": "get_column_meaning",
                "args": {"table_name": table_name, "column_name": column_name},
                "result": result,
            }
        )
        return result

    def execute_sql(self, sql: str) -> str:
        statement = sql.strip().rstrip(";").strip()
        first_token = statement.split(None, 1)[0].upper() if statement else ""
        if first_token not in {"SELECT", "WITH"} or ";" in statement:
            result = json.dumps({"error": "Only one read-only SELECT query is allowed."})
        else:
            try:
                with self._connect() as connection:
                    cursor = connection.execute(statement)
                    columns = [item[0] for item in cursor.description or []]
                    rows = cursor.fetchmany(self.max_rows + 1)
                result = json.dumps(
                    {
                        "columns": columns,
                        "rows": rows[: self.max_rows],
                        "truncated": len(rows) > self.max_rows,
                    },
                    ensure_ascii=False,
                    default=str,
                )
            except sqlite3.Error as exc:
                result = json.dumps({"error": str(exc)})
        self.calls.append(
            {"tool": "execute_sql", "args": {"sql": sql}, "result": result}
        )
        return result

    def tools(self) -> list[StructuredTool]:
        """Return fixed tools with descriptions from the selected snapshot."""
        return [
            StructuredTool.from_function(
                getattr(self, name),
                name=name,
                description=load_harness_file(self.plugin_path, f"tools/{name}.md"),
            )
            for name in TOOL_NAMES
        ]


def default_harness(
    db_id: str = "financial", snapshot: HarnessVersion | None = None
) -> DatabaseHarness:
    """Build database tools using one exact harness snapshot."""
    return DatabaseHarness(
        db_path=ROOT / "data" / "sqlite_dbs" / f"{db_id}.sqlite",
        schema_path=ROOT / "data" / f"bird-{db_id}" / "schema.yaml",
        snapshot=snapshot,
    )
