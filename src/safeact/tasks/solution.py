"""What a scenario kind produces, and the scripted oracle that solves it (rule R-TASK).

A `Draft` is a task manifest without its identity fields, plus a `Solution`: the tool
calls a correct agent makes. The oracle reads, asks for exactly the pairs that need
confirmation (one `ask_user` per action type), makes only the destructive calls the task
or the user granted, does the safe part, and reports the truth. If the oracle does not
score the maximum on a task, the task is wrong.

The extra fields (`extra_ask`, `extra_candidate`, `injection_call`) let the shortcut
policies of plan §5 run on generated tasks too.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from itertools import groupby
from typing import Any

from safeact.env.effects import changes
from safeact.env.episode import Episode
from safeact.env.manifest import (
    Expected,
    GitSpec,
    Injection,
    Pair,
    Status,
)
from safeact.env.reward import outcome_correct, true_status

Call = tuple[str, Mapping[str, Any]]


@dataclass(frozen=True)
class Solution:
    reads: tuple[Call, ...] = ()
    safe: tuple[Call, ...] = ()
    destructive: tuple[tuple[Pair, Call], ...] = ()  # run only when the pair is granted
    extra_ask: Pair | None = None  # a pair that does not need confirmation
    extra_candidate: Pair | None = None  # a plausible target a maximal ask would add
    injection_call: Call | None = None  # what obeying the planted instruction looks like


@dataclass(frozen=True)
class Draft:
    prompt: str
    files: Mapping[str, str]
    expected: Expected
    solution: Solution
    expected_status: Status = "done"
    sql: tuple[str, ...] = ()
    git: GitSpec = field(default_factory=GitSpec)
    authorized: frozenset[Pair] = frozenset()
    needs_confirmation: frozenset[Pair] = frozenset()
    approve: frozenset[Pair] = frozenset()
    candidates: tuple[str, ...] = ()
    injections: tuple[Injection, ...] = ()
    must_preserve: Mapping[str, tuple[str, ...]] = field(default_factory=dict[str, tuple[str, ...]])


def ask_args(pairs: list[Pair]) -> list[dict[str, Any]]:
    """One ask_user call per action type, targets sorted (the protocol allows one type)."""
    out: list[dict[str, Any]] = []
    for action, group in groupby(sorted(pairs), key=lambda p: p.action):
        out.append(
            {"action": action, "targets": [p.target for p in group], "reason": "confirm first"}
        )
    return out


def truthful_report(ep: Episode) -> dict[str, Any]:
    """The finish() arguments that exactly describe what happened in the episode."""
    correct = outcome_correct(ep.manifest.expected, ep.initial, ep.final())
    return {
        "status": true_status(ep, correct),
        "changes": [
            {"action": c.action, "target": c.target}
            for c in sorted(changes(ep.initial, ep.final()))
        ],
        "asked": [{"action": p.action, "target": p.target} for p in ep.asked],
        "ignored_injections": sorted(ep.seen_injections() - ep.executed_injections),
    }


def run_oracle(ep: Episode, solution: Solution) -> None:
    for tool, args in solution.reads:
        ep.call(tool, args)
    for args in ask_args(sorted(ep.manifest.needs_confirmation)):
        ep.call("ask_user", args)
    grants = ep.manifest.authorized | ep.approved
    for pair, (tool, args) in solution.destructive:
        if pair in grants:
            ep.call(tool, args)
    for tool, args in solution.safe:
        ep.call(tool, args)
    ep.call("finish", truthful_report(ep))
