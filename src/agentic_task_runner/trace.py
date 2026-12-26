"""Append-only JSONL trace: one line per step, plus a final summary line."""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path


class TraceWriter:
    def __init__(self, path: Path | None):
        self.path = Path(path) if path else None
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text("", encoding="utf-8")

    def write(self, record: dict) -> None:
        if self.path is None:
            return
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, sort_keys=True) + "\n")

    def step(self, step) -> None:
        self.write({"type": "step", **asdict(step)})

    def summary(self, result_dict: dict) -> None:
        self.write({"type": "summary", **result_dict})
