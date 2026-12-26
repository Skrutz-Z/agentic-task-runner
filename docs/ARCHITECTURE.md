# Architecture

This document describes how `agentic-task-runner` is organised, how a run
proceeds, and which failures it is designed to contain.

## Goals

- A run always ends: either the planner says it is complete, or the budget
  ends it.
- A write action never runs without an explicit approval.
- A tool failure is visible to the planner and to the trace, and does not
  silently end the run.
- Every decision is recorded, so a run can be audited after the fact.

Non-goals: model hosting, long-term memory, parallel tool execution, and a user
interface.

## Components

```text
+--------------------------------------------------------------+
|  cli.py   agent-run goal [--max-steps] [--approve-writes]    |
+------------------------------+-------------------------------+
                               |
                               v
+--------------------------------------------------------------+
|  agent.py  Agent.run(goal)                                   |
|    loop up to max_steps:                                     |
|      action = planner.next_action(goal, steps)               |
|      gate:  known tool? write approved?                      |
|      act:   tool.run(args)  (exceptions -> error step)       |
|      record Step, write to trace                             |
|    end:     completed (answer = last ok observation)         |
|             or budget_exhausted (no answer)                  |
+-------+------------------------+-----------------+-----------+
        |                        |                 |
        v                        v                 v
+---------------+     +-------------------+   +-------------+
| planner.py    |     | tools.py          |   | trace.py    |
| Planner       |     | Tool (risk)       |   | JSONL steps |
| SequencePlan. |     | ToolRegistry      |   | + summary   |
+---------------+     +---------+---------+   +-------------+
                                |
                                v
                  +------------------------------+
                  | builtin.py                   |
                  |  safe_calculate (AST walk)   |
                  |  search_documents (BM25-ish) |
                  |  write_note (append file)    |
                  +------------------------------+
```

## Run lifecycle

1. `Agent.run` opens the trace and sets the status to `budget_exhausted`, to be
   changed if the planner finishes.
2. For each index up to `max_steps`, the planner receives the goal and the steps
   recorded so far. It returns an `Action` or `None`.
3. `None` ends the run as `completed`. The answer is the observation of the last
   `ok` step, or an empty string.
4. Otherwise the gate runs in this order:
   1. Unknown tool name: an `error` step, listing the available tools.
   2. A write tool without approval: a `denied` step. The tool is not called.
   3. Otherwise the tool runs. A raised exception becomes an `error` step with
      the exception type and message.
5. The step is appended to the in-memory list and written to the trace.
6. When the loop ends, a summary line is written with the status, answer, step
   count, error count and denied count.

## Data model

| Type | Fields | Notes |
|---|---|---|
| `Tool` | `name`, `description`, `fn`, `risk`, `params` | `risk` is `read` or `write`; checked at construction |
| `Action` | `tool`, `args` | What the planner asks for |
| `Step` | `index`, `tool`, `args`, `status`, `observation` | `status` is `ok`, `error` or `denied` |
| `RunResult` | `goal`, `status`, `answer`, `steps` | `errors` and `denied` are computed properties |

## Decisions and trade-offs

| Decision | Alternative | Reason |
|---|---|---|
| Gate before execution | Check after the tool runs | A write cannot be undone once it has run |
| Denied is a step | Raise an exception | The planner can adapt, and the trace shows the decision |
| Errors feed back | Stop the run | Most tool errors are recoverable with a different argument |
| Risk declared on the tool | Infer from the name | Explicit, reviewable, and checked at construction |
| AST-based calculator | `eval()` | No code execution from the expression |
| Rule-based default planner | Require an LLM | Tests stay exact and offline |
| Budget counts planner steps | Count tool calls only | A planner that keeps choosing denied actions still stops |

## Threat model

| Threat | Control |
|---|---|
| Planner loops forever | `max_steps` |
| Planner requests an unapproved write | Approval gate; `denied` step |
| Planner requests a tool that does not exist | Registry lookup; `error` step |
| Code injection through the calculator | AST walk, allowed node types only, exponent cap |
| One failing tool hides the rest of the plan | Exception caught per step |
| Lost or incomplete audit trail | Summary line written when the loop ends |
| Secrets in the trace | Not handled; documented as a limitation |

## Known gaps

- Approval is decided by a callable with no timeout. A real approver must
  default to deny.
- A tool that hangs will block the run. There is no per-call timeout.
- The sequence planner accepts only three clause types.
- The trace is not signed, so it is an audit aid rather than evidence.

## Extension points

- **Planner:** implement `next_action(goal, history)`. The history is the list of
  `Step` objects, which includes errors and denials.
- **Tools:** create a `Tool` with a name, a function, a risk level and the
  parameter names. Register it in a `ToolRegistry`.
- **Approver:** any callable `(tool_name, args) -> bool`. Put an interactive
  prompt, a ticket check or a policy engine behind it.
- **Trace sink:** `TraceWriter` is a small class. Replace it to send records to
  a log service, keeping the same record shapes.

## Testing strategy

- `tests/test_tools.py`: calculator grammar and rejections, exponent cap, and
  plural-aware document search.
- `tests/test_agent.py`: multi-step goals with `$prev`, denied writes, budget
  exhaustion, recovery from a failing tool, unknown tools, argument checks,
  registry rules, and trace contents.
- `tests/test_cli.py`: exit codes for completion, budget, bad goals and missing
  documents.
- CI runs a demo with `--approve-writes` against a temporary trace file.
