"""The plan-act-observe loop, with budgets, approvals and failure recovery."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from agentic_task_runner.planner import Planner
from agentic_task_runner.tools import ToolRegistry
from agentic_task_runner.trace import TraceWriter

Approver = Callable[[str, dict], bool]


def deny_all(tool: str, args: dict) -> bool:
    return False


@dataclass(frozen=True)
class Step:
    index: int
    tool: str
    args: dict
    status: str  # "ok", "error", or "denied"
    observation: str


@dataclass(frozen=True)
class RunResult:
    goal: str
    status: str  # "completed" or "budget_exhausted"
    answer: str | None
    steps: tuple[Step, ...] = field(default_factory=tuple)

    @property
    def errors(self) -> int:
        return sum(1 for s in self.steps if s.status == "error")

    @property
    def denied(self) -> int:
        return sum(1 for s in self.steps if s.status == "denied")


class Agent:
    def __init__(
        self,
        tools: ToolRegistry,
        planner: Planner,
        *,
        max_steps: int = 10,
        approver: Approver = deny_all,
        trace_path: Path | None = None,
    ):
        if max_steps < 1:
            raise ValueError("max_steps must be at least 1")
        self.tools = tools
        self.planner = planner
        self.max_steps = max_steps
        self.approver = approver
        self.trace_path = trace_path

    def run(self, goal: str) -> RunResult:
        trace = TraceWriter(self.trace_path)
        steps: list[Step] = []
        status, answer = "budget_exhausted", None

        for index in range(self.max_steps):
            action = self.planner.next_action(goal, steps)
            if action is None:
                status = "completed"
                answer = next((s.observation for s in reversed(steps) if s.status == "ok"), "")
                break

            tool = self.tools.get(action.tool)
            if tool is None:
                step = Step(
                    index,
                    action.tool,
                    action.args,
                    "error",
                    f"unknown tool {action.tool!r}; available: {self.tools.names()}",
                )
            elif tool.risk == "write" and not self.approver(action.tool, action.args):
                step = Step(
                    index,
                    action.tool,
                    action.args,
                    "denied",
                    "approval was not given, so the write was skipped",
                )
            else:
                try:
                    step = Step(index, action.tool, action.args, "ok", tool.run(action.args))
                except Exception as exc:  # the agent observes the failure and continues
                    step = Step(
                        index, action.tool, action.args, "error", f"{type(exc).__name__}: {exc}"
                    )
            steps.append(step)
            trace.step(step)

        result = RunResult(goal=goal, status=status, answer=answer, steps=tuple(steps))
        trace.summary(
            {
                "goal": goal,
                "status": status,
                "answer": answer,
                "steps": len(steps),
                "errors": result.errors,
                "denied": result.denied,
            }
        )
        return result
