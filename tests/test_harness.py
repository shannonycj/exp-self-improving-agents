import json
import sqlite3

from harness import DatabaseHarness, TOOL_NAMES


def make_harness(tmp_path):
    db_path = tmp_path / "sample.sqlite"
    with sqlite3.connect(db_path) as connection:
        connection.execute("CREATE TABLE people (id INTEGER PRIMARY KEY, name TEXT)")
        connection.execute("INSERT INTO people VALUES (1, 'Ada')")
    schema_path = tmp_path / "schema.yaml"
    schema_path.write_text(
        """db_id: sample
tables:
  - table_name: people
    columns:
      - name: id
        type: INTEGER
        description: person identifier
      - name: name
        type: TEXT
        description: display name
        examples: [Ada]
""",
        encoding="utf-8",
    )
    return DatabaseHarness(db_path, schema_path)


def test_fixed_tool_names_and_schema_lookup(tmp_path):
    harness = make_harness(tmp_path)
    assert tuple(tool.name for tool in harness.tools()) == TOOL_NAMES
    assert json.loads(harness.list_tables()) == ["people"]
    columns = json.loads(harness.list_columns_for_table("people"))
    assert [column["name"] for column in columns] == ["id", "name"]
    assert json.loads(harness.get_column_meaning("people", "name"))["examples"] == ["Ada"]


def test_execute_sql_is_read_only(tmp_path):
    harness = make_harness(tmp_path)
    assert json.loads(harness.execute_sql("SELECT name FROM people"))["rows"] == [["Ada"]]
    assert "error" in json.loads(harness.execute_sql("DELETE FROM people"))
    assert "error" in json.loads(harness.execute_sql("SELECT 1; SELECT 2"))
