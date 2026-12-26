import pytest

from agentic_task_runner.builtin import safe_calculate, search_documents


def test_calculator_respects_precedence():
    assert safe_calculate("2 + 3 * 4") == "14"
    assert safe_calculate("(2 + 3) * 4") == "20"
    assert safe_calculate("7 / 2") == "3.5"


def test_calculator_rejects_names_and_calls():
    for bad in ["__import__('os').system('ls')", "open('x')", "abs(-1)", "x + 1"]:
        with pytest.raises((ValueError, SyntaxError, TypeError)):
            safe_calculate(bad)


def test_calculator_caps_exponents():
    with pytest.raises(ValueError):
        safe_calculate("2 ** 100")


def test_search_finds_best_paragraph(tmp_path):
    (tmp_path / "a.md").write_text("Shipping takes three days.\n\nRefunds take five days.")
    assert "Refunds" in search_documents(tmp_path, "refund days")


def test_search_rejects_empty_query(tmp_path):
    with pytest.raises(ValueError):
        search_documents(tmp_path, "a an")
