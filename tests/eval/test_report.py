"""R-RESULTS: published numbers are generated from the run registry and kept in sync."""

from pathlib import Path

import pytest

from safeact.eval.report import END, START, splice_readme, write_or_check

ROOT = Path(__file__).resolve().parents[2]


def test_results_page_and_readme_block_match_the_registry() -> None:
    assert write_or_check(ROOT, check=True) == []


def test_splice_replaces_only_the_block() -> None:
    doc = f"intro\n{START}\nold\n{END}\noutro\n"
    assert splice_readme(doc, f"{START}\nnew\n{END}") == f"intro\n{START}\nnew\n{END}\noutro\n"
    with pytest.raises(ValueError):
        splice_readme("no markers", "x")
