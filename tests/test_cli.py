from agentic_task_runner.cli import main


def test_cli_completes_and_writes_trace(tmp_path, capsys):
    code = main(
        [
            "calculate 2+5 then find refund policy",
            "--docs",
            "examples/docs",
            "--notes",
            str(tmp_path / "n.txt"),
            "--trace",
            str(tmp_path / "t.jsonl"),
        ]
    )
    out = capsys.readouterr().out
    assert code == 0
    assert "status=completed" in out
    assert (tmp_path / "t.jsonl").exists()


def test_cli_budget_exit_code(tmp_path):
    assert (
        main(
            [
                "calculate 1+1 then calculate 2+2",
                "--max-steps",
                "1",
                "--notes",
                str(tmp_path / "n.txt"),
                "--trace",
                str(tmp_path / "t.jsonl"),
            ]
        )
        == 2
    )


def test_cli_bad_goal_exits_three(tmp_path):
    assert (
        main(
            [
                "make coffee",
                "--notes",
                str(tmp_path / "n.txt"),
                "--trace",
                str(tmp_path / "t.jsonl"),
            ]
        )
        == 3
    )


def test_cli_missing_docs_exits_three(tmp_path):
    assert main(["calculate 1", "--docs", str(tmp_path / "nope")]) == 3
