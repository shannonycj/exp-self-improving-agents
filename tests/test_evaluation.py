import sqlite3

from evaluation import evaluate_sql


def make_database(tmp_path):
    path = tmp_path / "eval.sqlite"
    with sqlite3.connect(path) as connection:
        connection.execute("CREATE TABLE values_table (value INTEGER)")
        connection.executemany("INSERT INTO values_table VALUES (?)", [(2,), (1,), (2,)])
    return path


def test_result_comparison_ignores_row_order(tmp_path):
    path = make_database(tmp_path)
    result = evaluate_sql(
        "SELECT value FROM values_table ORDER BY value DESC",
        "SELECT value FROM values_table ORDER BY value ASC",
        path,
    )
    assert result["correct"] is True


def test_missing_invalid_and_mismatched_sql_are_wrong(tmp_path):
    path = make_database(tmp_path)
    assert evaluate_sql(None, "SELECT 1", path)["reason"] == "no_valid_sql"
    assert evaluate_sql("SELECT missing FROM values_table", "SELECT 1", path)["reason"] == "predicted_sql_error"
    assert evaluate_sql("SELECT 1", "SELECT 2", path)["reason"] == "result_mismatch"
