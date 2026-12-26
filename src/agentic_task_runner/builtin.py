"""Built-in tools: a safe calculator, a document search, and a note writer."""

from __future__ import annotations

import ast
import math
import operator
import re
from pathlib import Path

from agentic_task_runner.tools import Tool

_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_MAX_EXPONENT = 12


def _eval(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        value = _eval(node.operand)
        return value if isinstance(node.op, ast.UAdd) else -value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        left, right = _eval(node.left), _eval(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > _MAX_EXPONENT:
            raise ValueError("exponent too large")
        return _OPS[type(node.op)](left, right)
    raise ValueError("only numbers and + - * / % ** are allowed")


def safe_calculate(expression: str) -> str:
    """Evaluate arithmetic without eval(): the AST is checked node by node."""
    tree = ast.parse(expression.strip(), mode="eval")
    value = _eval(tree)
    if isinstance(value, float) and math.isfinite(value) and value.is_integer():
        value = int(value)
    return str(value)


def _terms(text: str) -> set[str]:
    """Lower-case words with a light plural stem, so "refunds" matches "refund"."""
    words = re.findall(r"[a-z0-9]+", text.lower())
    return {w[:-1] if len(w) > 3 and w.endswith("s") else w for w in words if len(w) > 2}


def search_documents(docs_dir: Path, query: str) -> str:
    """Return the best-matching paragraph by simple term overlap."""
    terms = _terms(query)
    if not terms:
        raise ValueError("query has no searchable words")
    best, best_score = "", 0
    for path in sorted(Path(docs_dir).glob("*.md")):
        for para in path.read_text(encoding="utf-8").split("\n\n"):
            score = len(terms & _terms(para))
            if score > best_score:
                best, best_score = f"[{path.name}] {para.strip()}", score
    return best or "No matching passage found."


def write_note(notes_path: Path, text: str) -> str:
    notes_path.parent.mkdir(parents=True, exist_ok=True)
    with notes_path.open("a", encoding="utf-8") as handle:
        handle.write(text.strip() + "\n")
    return f"Saved note to {notes_path.name}."


def default_tools(docs_dir: Path, notes_path: Path) -> list[Tool]:
    return [
        Tool(
            "calculate",
            "Evaluate an arithmetic expression.",
            safe_calculate,
            risk="read",
            params=("expression",),
        ),
        Tool(
            "search_docs",
            "Find the most relevant paragraph in the documents.",
            lambda query: search_documents(docs_dir, query),
            risk="read",
            params=("query",),
        ),
        Tool(
            "write_note",
            "Append a note to the notes file (requires approval).",
            lambda text: write_note(notes_path, text),
            risk="write",
            params=("text",),
        ),
    ]
