"""Typed tools. Each tool declares whether it reads or writes, so approvals can gate writes."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    fn: Callable[..., str]
    risk: str = "read"  # "read" or "write"
    params: tuple[str, ...] = field(default_factory=tuple)

    def __post_init__(self):
        if self.risk not in ("read", "write"):
            raise ValueError(f"tool {self.name!r} has unknown risk {self.risk!r}")

    def run(self, args: dict[str, Any]) -> str:
        missing = [p for p in self.params if p not in args]
        if missing:
            raise ValueError(f"tool {self.name!r} is missing arguments: {', '.join(missing)}")
        return str(self.fn(**{p: args[p] for p in self.params}))


class ToolRegistry:
    def __init__(self, tools: list[Tool] | None = None):
        self._tools: dict[str, Tool] = {}
        for tool in tools or []:
            self.register(tool)

    def register(self, tool: Tool) -> None:
        if tool.name in self._tools:
            raise ValueError(f"duplicate tool name {tool.name!r}")
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    def names(self) -> list[str]:
        return sorted(self._tools)
