import sqlite3

from candidate_regression import analyze_candidate_regressions


def test_candidate_regression_requires_wrong_final_and_correct_intermediate(tmp_path):
    database_dir = tmp_path / "dbs"
    database_dir.mkdir()
    db_path = database_dir / "sample.sqlite"
    with sqlite3.connect(db_path) as connection:
        connection.execute("CREATE TABLE values_table (value INTEGER)")
        connection.executemany(
            "INSERT INTO values_table VALUES (?)",
            [(1,), (2,)],
        )
    traces = [
        {
            "question_id": 1,
            "db_id": "sample",
            "reference_sql": "SELECT value FROM values_table WHERE value = 1",
            "evaluation": {"correct": False},
            "tool_calls": [
                {
                    "tool": "execute_sql",
                    "args": {
                        "sql": "SELECT value FROM values_table WHERE value = 1"
                    },
                },
                {
                    "tool": "execute_sql",
                    "args": {"sql": "SELECT value FROM values_table"},
                },
            ],
        },
        {
            "question_id": 2,
            "db_id": "sample",
            "reference_sql": "SELECT value FROM values_table WHERE value = 1",
            "evaluation": {"correct": True},
            "tool_calls": [
                {
                    "tool": "execute_sql",
                    "args": {
                        "sql": "SELECT value FROM values_table WHERE value = 1"
                    },
                }
            ],
        },
    ]

    report = analyze_candidate_regressions(traces, database_dir)

    assert report["erroneous_final_count"] == 1
    assert report["candidate_regression_count"] == 1
    assert report["candidate_regression_question_ids"] == [1]
    assert report["cases"][0]["correct_execute_sql_indices"] == [1]
