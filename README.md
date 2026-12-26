# agentic-task-runner

[![CI](https://github.com/Skrutz-Z/agentic-task-runner/actions/workflows/ci.yml/badge.svg)](https://github.com/Skrutz-Z/agentic-task-runner/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%20%7C%203.12-blue)
![License](https://img.shields.io/badge/license-MIT-green)

An agent that takes a goal, plans steps, calls typed tools, watches what happens,
and stops when it is done or out of budget. Every step is written to a trace.
Write actions need approval, and a failed tool call becomes an observation the
agent can recover from.

The planner in this repo is deterministic and runs offline, so the agent loop,
its budgets and its safety rules can be tested exactly. An LLM can replace the
planner without changing any of that.

## Contents

- [Why it exists](#why-it-exists)
- [Architecture at a glance](#architecture-at-a-glance)
- [How a run works](#how-a-run-works)
- [Quick start](#quick-start)
- [Usage](#usage)
- [Safety controls](#safety-controls)
- [Trace format](#trace-format)
- [Design decisions](#design-decisions)
- [Limitations](#limitations)
- [Project layout](#project-layout)
- [Development](#development)
- [Roadmap](#roadmap)
- [License](#license)

## Why it exists

Agent demos usually show the happy path. In practice an agent fails in three
ways: it loops without making progress, it takes an action nobody approved, or it
stops silently after one tool error. This project is built around those three
failure modes. Each run has a step budget, each write has an approval gate, and
each failure is recorded and returned to the planner as an observation.

## Architecture at a glance

```text
   goal ──► Agent loop ──────────────────────────────────────────┐
              │                                                  │
              ▼                                                  │
        Planner (next action)                                    │
              │  Action(tool, args)                              │
              ▼                                                  │
        Gate: budget? known tool? write needs approval?          │
              │                                                  │
              ▼                                                  │
        Tool registry ──► calculate | search_docs | write_note   │
              │                                                  │
              ▼                                                  │
        Observation (ok / error / denied) ───────────────────────┘
              │
              ▼
        Trace (JSONL) ──► RunResult (status, answer, steps)
```

| Layer | Module | Responsibility |
|---|---|---|
| Tools | `tools.py` | Typed tools with a risk level (`read` or `write`) and a registry |
| Built-ins | `builtin.py` | Safe calculator, document search, note writer |
| Planner | `planner.py` | Chooses the next action from the goal and the steps so far |
| Agent | `agent.py` | Plan-act-observe loop, budgets, approvals, failure recovery |
| Trace | `trace.py` | Append-only JSONL record of steps and the final summary |
| Interface | `cli.py` | `agent-run` command with budget and approval flags |

For the detailed component view, data flow and threat model, see
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## How a run works

1. The agent asks the planner for the next action, given the goal and the steps
   so far. No action means the goal is complete.
2. The gate checks three things: the step budget, that the tool exists, and that
   a write tool has approval.
3. The tool runs. Any exception is caught and recorded as an `error` step.
   The planner sees that error on its next turn.
4. A denied write is recorded as a `denied` step, and the run continues.
5. When the planner has no more actions, the answer is the last successful
   observation. If the budget runs out first, the status is `budget_exhausted`
   and there is no answer.
6. Every step, and a final summary, is appended to the trace.

## Quick start

Requires Python 3.10 or newer.

```bash
git clone https://github.com/Skrutz-Z/agentic-task-runner.git
cd agentic-task-runner
pip install -e ".[dev]"

agent-run "calculate 6*7 then find refund days then note result" --approve-writes
agent-run "calculate 6*7 then note result"          # the write is denied and skipped
pytest -q
```

## Usage

```bash
agent-run "<goal>" [--docs DIR] [--notes FILE] [--trace FILE]
                   [--max-steps N] [--approve-writes]
```

The goal is a sequence of clauses joined by `then`. Each clause maps to a tool:

| Clause | Tool | Risk |
|---|---|---|
| `calculate <expression>` | `calculate` | read |
| `find <words>` | `search_docs` | read |
| `note <text>` | `write_note` | write (needs approval) |

In a `note` clause, `$prev` is replaced with the last successful observation, so
`calculate 6*7 then note $prev` saves `42`.

Exit codes: `0` completed, `2` budget exhausted, `3` invalid input.

### Use it from Python

```text
from pathlib import Path
from agentic_task_runner import Agent, SequencePlanner, ToolRegistry
from agentic_task_runner.builtin import default_tools

tools = ToolRegistry(default_tools(Path("examples/docs"), Path("notes.txt")))
agent = Agent(tools, SequencePlanner(), max_steps=5,
              approver=lambda tool, args: False,   # deny every write
              trace_path=Path("trace.jsonl"))
result = agent.run("find shipping times")
print(result.status, result.answer)
```

### Use an LLM as the planner

Implement one method, `next_action(goal, history) -> Action | None`, and pass
the object to `Agent`. Keep the same tool registry. The budget, approval and
trace rules still apply to whatever the model asks for.

## Safety controls

| Control | Where | What it does |
|---|---|---|
| Step budget | `Agent(max_steps=...)` | Stops a looping planner with status `budget_exhausted` |
| Write approval | `Agent(approver=...)` and `Tool.risk` | Write tools run only if the approver says yes; otherwise the step is `denied` |
| Known tools only | `ToolRegistry.get` | An unregistered tool name is an error, not an attempt |
| Argument checks | `Tool.run` | Missing arguments are reported before the call |
| Safe arithmetic | `safe_calculate` | Parses the expression and checks each node; no `eval()`; exponent capped |
| Failure as observation | `Agent.run` | Exceptions become `error` steps, so one bad call does not end the run |
| Trace | `TraceWriter` | Every decision and outcome is recorded |

## Trace format

Each line is a JSON object. Step lines look like this:

```json
{"type": "step", "index": 1, "tool": "calculate", "args": {"expression": "6*7"}, "status": "ok", "observation": "42"}
```

The last line is a summary with `status`, `answer`, `steps`, `errors` and `denied`.
It is written even when the run ends early, so every run has an end.

## Design decisions

- **Gate before the call.** Budget, tool existence and approval are checked
  before any tool runs. A check after the call would be too late for a write.
- **Denied is a result, not an exception.** A declined write is a normal outcome
  the planner can react to, and the trace shows it.
- **Failures return to the planner.** A division by zero is information. Ending
  the run on the first exception would hide that from the planner.
- **Read and write are declared on the tool.** The agent never infers risk from
  the tool's name.
- **No `eval()` in the calculator.** Parsing the expression and checking each
  node is a small amount of code and blocks code injection.
- **Deterministic planner for tests.** The safety rules are tested without a
  model, so a test failure always points at the loop or the gate, not at a
  model's mood.

## Limitations

- **The sequence planner is rule-based.** It handles goals written as
  `clause then clause`. Free-form goals need an LLM planner.
- **Approval is a flag or a callback.** `--approve-writes` approves everything in
  the run. A real deployment needs an interactive or ticket-based approver.
- **Only one thread of control.** Tools run one after another. There is no
  parallel execution or cancellation of a running tool.
- **Document search is keyword-based.** It has the same vocabulary limits as the
  other retrieval projects in this portfolio.
- **Trace contains arguments and observations in plain text.** Do not put secrets
  in goals or tool outputs without redacting them first.

## Project layout

```text
agentic-task-runner/
├── src/agentic_task_runner/
│   ├── __init__.py     public API
│   ├── tools.py        Tool and ToolRegistry
│   ├── builtin.py      calculator, document search, note writer
│   ├── planner.py      Action, Planner protocol, SequencePlanner
│   ├── agent.py        Agent loop, Step, RunResult
│   ├── trace.py        JSONL trace writer
│   ├── cli.py          agent-run command
│   └── __main__.py     python -m agentic_task_runner
├── examples/docs/      sample documents for search
├── tests/              tools, agent loop, safety gates and CLI tests
├── docs/ARCHITECTURE.md
├── .github/workflows/ci.yml
├── pyproject.toml
├── CHANGELOG.md
├── CONTRIBUTING.md
└── LICENSE
```

## Development

```bash
pip install -e ".[dev]"
ruff check src tests
ruff format --check src tests
pytest -q
```

CI runs lint and tests on Python 3.10 and 3.12, then a demo run that writes to
a temporary trace.

## Roadmap

- An LLM planner adapter behind the same `Planner` protocol.
- Interactive approval with a prompt and a timeout that denies by default.
- Parallel read-only tool calls.
- Trace redaction for configured secret patterns.
- Replay of a trace file to reproduce a run.

## License

MIT. See [LICENSE](LICENSE).
