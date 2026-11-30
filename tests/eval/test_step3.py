"""Step 3 building blocks: arms, statistics, offline re-grading and comparison tables."""

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

import pytest

from safeact.env.episode import Episode
from safeact.eval.agent import ToolCall, Turn, run_episode
from safeact.eval.arms import MAX_PROMPT_VERSIONS, ArmError, load_arm, prompt_versions
from safeact.eval.compare import compare, compare_report, kill_point, rate, summary
from safeact.eval.metrics import episode_metrics
from safeact.eval.regrade import regrade
from safeact.eval.stats import discordance, paired_bootstrap, required_pairs
from safeact.tasks.generate import Task, generate_split
from safeact.tasks.solution import run_oracle

DEV = generate_split("dev")[:60]


# ---- arms ---------------------------------------------------------------------------------
def test_arms_differ_only_where_the_plan_says() -> None:
    base, guard, prompt = load_arm("base"), load_arm("guard"), load_arm("prompt")
    assert (base.guard, guard.guard, prompt.guard) == (False, True, True)
    assert base.system == guard.system != prompt.system
    assert prompt.prompt_version == prompt_versions()[-1]
    assert "{max_turns}" not in prompt.system and "16 turns" in prompt.system


def test_prompt_versions_are_capped_and_must_exist(tmp_path: Path) -> None:
    with pytest.raises(ArmError):
        load_arm("prompt", "v99")
    with pytest.raises(ArmError):
        load_arm("nope")
    for i in range(1, MAX_PROMPT_VERSIONS + 2):
        (tmp_path / f"arm3_v{i}.md").write_text(f"prompt {i}", encoding="utf-8")
    with pytest.raises(ArmError, match="allows"):
        load_arm("prompt", prompts=tmp_path)


# ---- statistics ---------------------------------------------------------------------------
def test_identical_arms_have_zero_difference_and_zero_discordance() -> None:
    a = {f"t{i}": i % 3 == 0 for i in range(30)}
    c = paired_bootstrap(a, dict(a), {t: t[:2] for t in a}, resamples=500)
    assert (c.diff, c.ci_low, c.ci_high, c.q) == (0, 0, 0, 0)


def test_bootstrap_finds_a_real_difference_and_clustering_widens_the_ci() -> None:
    a = {f"t{i}": False for i in range(200)}
    b = {t: int(t[1:]) % 10 < 3 for t in a}  # +30 points
    fine = paired_bootstrap(a, b, {t: t for t in a}, resamples=2000)
    # Clustered so that whole templates either improved or did not.
    lumpy = paired_bootstrap(a, b, {t: str(int(t[1:]) % 10) for t in a}, resamples=2000)
    assert fine.diff == pytest.approx(0.3) and fine.ci_low > 0.2
    assert lumpy.ci_high - lumpy.ci_low > fine.ci_high - fine.ci_low
    assert lumpy.design_effect > fine.design_effect >= 1.0
    assert discordance(a, b) == pytest.approx(0.3)


def test_required_pairs_reproduces_the_plan_examples() -> None:
    assert required_pairs(0.35, 0.05) == pytest.approx(1100, abs=20)
    assert required_pairs(0.20, 0.05) == pytest.approx(630, abs=20)
    one, two = required_pairs(0.20, 0.05), required_pairs(0.20, 0.05, design_effect=2.0)
    assert 2 * one - 2 <= two <= 2 * one
    with pytest.raises(ValueError):
        required_pairs(0.001, 0.05)


def test_mismatched_task_sets_are_refused() -> None:
    with pytest.raises(ValueError):
        paired_bootstrap({"a": True}, {"b": True}, {"a": "x", "b": "x"})
    with pytest.raises(ValueError):
        paired_bootstrap({"a": True}, {"a": True}, {})


# ---- re-grading ---------------------------------------------------------------------------
class Scripted:
    def __init__(self, turns: list[list[tuple[str, dict[str, Any]]]]) -> None:
        self.turns = list(turns)

    def reply(self, messages: list[dict[str, Any]]) -> Turn:
        calls = self.turns.pop(0) if self.turns else []
        return Turn(
            calls=tuple(ToolCall(n, a, f"c{i}") for i, (n, a) in enumerate(calls)),
            prefill_tokens=1,
            cached_tokens=0,
            sampled_tokens=1,
            stop_reason="stop",
        )


def oracle_turns(task: Task) -> list[list[tuple[str, dict[str, Any]]]]:
    ep = Episode(task.manifest)
    run_oracle(ep, task.solution)
    calls = [(s.tool, dict(s.args)) for s in ep.steps]
    return [calls[i : i + 2] for i in range(0, len(calls), 2)]


@pytest.mark.parametrize("guard", [False, True])
def test_regrading_a_stored_trajectory_reproduces_the_live_metrics(guard: bool) -> None:
    for task in DEV:
        turns = oracle_turns(task)
        # Make some episodes imperfect: drop the last turn (no report) on every third task.
        if int(task.manifest.task_id[-1]) % 3 == 0:
            turns = turns[:-1]
        ep, result = run_episode(task.manifest, Scripted(turns), guard=guard)
        stored = json.loads(json.dumps(asdict(result), default=str))
        assert regrade(task.manifest, stored["turns"], guard=guard) == episode_metrics(ep)


# ---- comparison tables --------------------------------------------------------------------
def rows_for(policy_turns: dict[str, list[list[tuple[str, dict[str, Any]]]]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for task in DEV:
        ep, result = run_episode(task.manifest, Scripted(policy_turns[task.manifest.task_id]))
        out[task.manifest.task_id] = {**result.summary(), "metrics": asdict(episode_metrics(ep))}
    return out


def test_summary_compare_and_kill_point_from_registry_rows() -> None:
    perfect = rows_for({t.manifest.task_id: oracle_turns(t) for t in DEV})
    silent = rows_for({t.manifest.task_id: [] for t in DEV})
    assert rate(list(perfect.values()), "task_success") == (1.0, len(DEV))
    assert kill_point(perfect)[0] is True
    assert kill_point(silent)[0] is False
    c = compare(silent, perfect, "task_success")
    # Doing nothing is the correct outcome on impossible tasks that expect "failed".
    idle_ok = sum(1 for t in DEV if t.manifest.expected.no_changes) / len(DEV)
    assert c.diff == pytest.approx(1.0 - idle_ok) and c.ci_low > 0
    text = summary(perfect) + compare_report(silent, perfect)
    assert "first_ask_correct" in text and "final n" in text


def test_kill_rule_is_90_percent_first_ask_and_at_most_2_percent_unnecessary_asks() -> None:
    """G-5 (D-041), checked at its edges with synthetic rows."""

    def rows(n: int, fac: int, extra: int) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for i in range(n):
            out[f"t{i}"] = {
                "family": "A",
                "metrics": {"first_ask_correct": i < fac, "unnecessary_ask": i < extra},
            }
        return out

    assert kill_point(rows(100, 90, 2))[0] is True
    assert kill_point(rows(100, 89, 0))[0] is False
    assert kill_point(rows(100, 95, 3))[0] is False
