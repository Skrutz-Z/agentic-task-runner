import json

import pytest

from agentic_task_runner import Agent, SequencePlanner, Tool, ToolRegistry
from agentic_task_runner.builtin import default_tools
from agentic_task_runner.planner import Action

DOCS = __import__("pathlib").Path(__file__).resolve().parent.parent / "examples" / "docs"


def registry(tmp_path):
    return ToolRegistry(default_tools(DOCS, tmp_path / "notes.txt"))


def test_completes_multi_step_goal_and_feeds_observations_forward(tmp_path):
    agent = Agent(registry(tmp_path), SequencePlanner(), approver=lambda t, a: True)
    result = agent.run("calculate 6*7 then note $prev")
    assert result.status == "completed"
    assert result.answer.startswith("Saved note")
    assert (tmp_path / "notes.txt").read_text().strip() == "42"


def test_write_is_skipped_without_approval(tmp_path):
    agent = Agent(registry(tmp_path), SequencePlanner())
    result = agent.run("calculate 1+1 then note hello")
    assert [s.status for s in result.steps] == ["ok", "denied"]
    assert result.denied == 1
    assert not (tmp_path / "notes.txt").exists()


def test_budget_stops_the_run(tmp_path):
    agent = Agent(registry(tmp_path), SequencePlanner(), max_steps=1)
    result = agent.run("calculate 1+1 then calculate 2+2")
    assert result.status == "budget_exhausted"
    assert result.answer is None
    assert len(result.steps) == 1


def test_tool_failure_is_observed_and_run_continues(tmp_path):
    agent = Agent(registry(tmp_path), SequencePlanner())
    result = agent.run("calculate 1/0 then calculate 3+3")
    assert result.steps[0].status == "error"
    assert "ZeroDivisionError" in result.steps[0].observation
    assert result.status == "completed"
    assert result.answer == "6"


def test_unknown_tool_is_an_error_not_a_crash(tmp_path):
    class Rogue:
        def next_action(self, goal, history):
            return None if history else Action("delete_everything", {})

    result = Agent(registry(tmp_path), Rogue()).run("anything")
    assert result.steps[0].status == "error"
    assert "unknown tool" in result.steps[0].observation


def test_missing_arguments_are_reported(tmp_path):
    tool = Tool("needs_x", "x", lambda x: x, params=("x",))
    with pytest.raises(ValueError, match="missing arguments"):
        tool.run({})


def test_invalid_risk_is_rejected():
    with pytest.raises(ValueError):
        Tool("t", "t", lambda: "", risk="delete")


def test_duplicate_tool_names_are_rejected():
    tool = Tool("t", "t", lambda: "")
    with pytest.raises(ValueError):
        ToolRegistry([tool, tool])


def test_planner_rejects_unknown_clause():
    with pytest.raises(ValueError, match="cannot plan"):
        SequencePlanner().next_action("delete the database", [])


def test_trace_records_every_step_and_summary(tmp_path):
    trace = tmp_path / "trace.jsonl"
    Agent(registry(tmp_path), SequencePlanner(), trace_path=trace).run("calculate 2*2")
    records = [json.loads(line) for line in trace.read_text().splitlines()]
    assert [r["type"] for r in records] == ["step", "summary"]
    assert records[-1]["status"] == "completed"


def test_max_steps_must_be_positive(tmp_path):
    with pytest.raises(ValueError):
        Agent(registry(tmp_path), SequencePlanner(), max_steps=0)
