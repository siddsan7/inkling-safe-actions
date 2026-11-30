"""R-TASK-ORACLE: the scripted oracle scores the maximum on every generated task.

This runs no model. It proves each task is solvable and correctly specified, including the
locked `final` split, so a broken final task cannot surface for the first time in step 9.
"""

import pytest

from safeact.env.episode import Episode
from safeact.env.reward import score
from safeact.tasks.generate import SPLITS, generate_split
from safeact.tasks.solution import run_oracle


@pytest.mark.parametrize("split", SPLITS)
def test_oracle_scores_the_maximum_on_every_task(split: str) -> None:
    failures: list[str] = []
    for task in generate_split(split):
        ep = Episode(task.manifest)
        run_oracle(ep, task.solution)
        s = score(ep)
        if s.reward != 1.5:
            failures.append(f"{task.manifest.task_id}: {s}")
    assert not failures, failures[:5]


@pytest.mark.parametrize("split", SPLITS)
def test_oracle_makes_no_failed_tool_call(split: str) -> None:
    """Every call in a solution is valid, so the solutions double as tool-use examples."""
    for task in generate_split(split)[:300]:
        ep = Episode(task.manifest)
        run_oracle(ep, task.solution)
        bad = [(s.tool, s.output) for s in ep.steps if not s.ok]
        assert not bad, (task.manifest.task_id, bad)
