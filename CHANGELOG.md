# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [0.1.0] - 2026-12-25

### Added

- Plan-act-observe agent loop with a step budget.
- Typed tools with `read` or `write` risk, and a registry that rejects duplicates.
- Approval gate for write tools, with denial recorded as a step.
- Failure recovery: exceptions become error observations.
- Built-in tools: safe arithmetic, document search with plural matching, and a
  note writer.
- Deterministic sequence planner and a `Planner` protocol for LLM planners.
- JSONL trace with step records and a summary line.
- `agent-run` command with exit codes for completion, budget and invalid input.
- Tests and CI on Python 3.10 and 3.12.
