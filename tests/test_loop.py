import json
import sys

import loop
from harness import HarnessVersion


def test_resume_counts_existing_history_toward_iteration_target(
    tmp_path, monkeypatch
):
    run_dir = tmp_path / "runs"
    tag_dir = run_dir / "trial"
    tag_dir.mkdir(parents=True)
    (tag_dir / "history.json").write_text(
        json.dumps(
            [
                {
                    "tag": "trial",
                    "version": 0,
                    "correct": 1,
                    "total": 1,
                    "accuracy": 1.0,
                    "proposal": str(tag_dir / "v0" / "proposal.json"),
                }
            ]
        ),
        encoding="utf-8",
    )
    first = HarnessVersion("trial", 1, tmp_path / "plugins" / "trial" / "v1")
    monkeypatch.setattr(loop, "resolve_harness", lambda tag: first)

    evaluated = []

    def fake_run_benchmark(dataset, trace_path, snapshot, limit, resume):
        evaluated.append((snapshot.version, resume))
        trace_path.parent.mkdir(parents=True, exist_ok=True)
        trace_path.write_text("{}\n", encoding="utf-8")
        return {
            "tag": snapshot.tag,
            "version": snapshot.version,
            "correct": 1,
            "total": 1,
            "accuracy": 1.0,
        }

    monkeypatch.setattr(loop, "run_benchmark", fake_run_benchmark)
    monkeypatch.setattr(
        loop,
        "propose_changes",
        lambda trace_path, snapshot: {
            "changes": [
                {
                    "path": "system_prompt.md",
                    "content": f"v{snapshot.version + 1}",
                    "reason": "test",
                }
            ]
        },
    )
    monkeypatch.setattr(
        loop,
        "commit_proposal",
        lambda proposal, snapshot: HarnessVersion(
            snapshot.tag,
            snapshot.version + 1,
            snapshot.path.parent / f"v{snapshot.version + 1}",
        ),
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "loop.py",
            "--tag",
            "trial",
            "--iterations",
            "3",
            "--run-dir",
            str(run_dir),
            "--commit",
            "--resume",
        ],
    )

    loop.main()

    assert evaluated == [(1, True), (2, True)]
    history = json.loads((tag_dir / "history.json").read_text(encoding="utf-8"))
    assert [record["version"] for record in history] == [0, 1, 2]
