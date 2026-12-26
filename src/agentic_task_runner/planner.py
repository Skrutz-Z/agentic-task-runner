"""Planners choose the next action from the goal and the steps so far.

``SequencePlanner`` is deterministic and offline. It reads a goal such as
"calculate 6*7 then note result". Any LLM-backed planner can implement the same
``next_action`` method; the agent enforces budgets and approvals either way.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True)
class Action:
    tool: str
    args: dict[str, Any]


class Planner(Protocol):
    def next_action(self, goal: str, history: list) -> Action | None: ...


class SequencePlanner:
    """Splits the goal on " then " and maps each clause to a tool call.

    "$prev" in an argument is replaced with the last successful observation.
    """

    CLAUSES = (
        (re.compile(r"^calculate\s+(?P<expression>.+)$"), "calculate"),
        (re.compile(r"^find\s+(?P<query>.+)$"), "search_docs"),
        (re.compile(r"^note\s+(?P<text>.+)$"), "write_note"),
    )

    def __init__(self):
        self._clauses: list[str] | None = None

    def _parse(self, goal: str) -> list[Action]:
        actions = []
        for clause in re.split(r"\s+then\s+", goal.strip(), flags=re.IGNORECASE):
            for pattern, tool in self.CLAUSES:
                match = pattern.match(clause.strip())
                if match:
                    key, value = next(iter(match.groupdict().items()))
                    arg_name = {
                        "calculate": "expression",
                        "search_docs": "query",
                        "write_note": "text",
                    }[tool]
                    actions.append(Action(tool, {arg_name: value.strip()}))
                    break
            else:
                raise ValueError(f"cannot plan clause: {clause!r}")
        return actions

    def next_action(self, goal: str, history: list) -> Action | None:
        if self._clauses is None:
            self._clauses = self._parse(goal)
        index = len(history)
        if index >= len(self._clauses):
            return None
        action = self._clauses[index]
        last_ok = next((s.observation for s in reversed(history) if s.status == "ok"), None)
        args = {k: (last_ok or "") if v == "$prev" else v for k, v in action.args.items()}
        return Action(action.tool, args)
