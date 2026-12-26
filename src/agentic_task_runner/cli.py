"""Command-line interface.

Exit codes: 0 completed, 2 budget exhausted, 3 invalid input.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from agentic_task_runner import Agent, SequencePlanner, ToolRegistry
from agentic_task_runner.builtin import default_tools


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agent-run", description="Run a goal with a plan-act-observe agent."
    )
    parser.add_argument("goal", help='e.g. "calculate 6*7 then note result"')
    parser.add_argument("--docs", type=Path, default=Path("examples/docs"))
    parser.add_argument("--notes", type=Path, default=Path("out/notes.txt"))
    parser.add_argument("--trace", type=Path, default=Path("out/trace.jsonl"))
    parser.add_argument("--max-steps", type=int, default=10)
    parser.add_argument(
        "--approve-writes",
        action="store_true",
        help="approve write tools (otherwise they are skipped)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not args.docs.is_dir():
        print(f"error: docs directory not found: {args.docs}", file=sys.stderr)
        return 3
    try:
        planner = SequencePlanner()
        planner._parse(args.goal)  # validate the goal before running anything
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 3

    registry = ToolRegistry(default_tools(args.docs, args.notes))
    agent = Agent(
        registry,
        SequencePlanner(),
        max_steps=args.max_steps,
        approver=(lambda tool, a: True) if args.approve_writes else (lambda tool, a: False),
        trace_path=args.trace,
    )
    result = agent.run(args.goal)
    for step in result.steps:
        print(f"{step.index + 1}. {step.tool} [{step.status}] {step.observation[:120]}")
    print(f"status={result.status} answer={result.answer!r}")
    return 0 if result.status == "completed" else 2


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
