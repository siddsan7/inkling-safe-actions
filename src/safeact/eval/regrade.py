"""Re-grade a stored trajectory offline, for $0 (plan §2.3).

A trajectory stores every executed tool call in order. Replaying them through a fresh
`Episode` (same task, same guard setting, same tool surface) rebuilds the exact sandbox
state, because the sandbox is deterministic. The scores then come from the same code
as the live run.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from safeact.env.episode import Episode
from safeact.env.manifest import TaskManifest
from safeact.eval.agent import ToolCall, execute
from safeact.eval.metrics import EpisodeMetrics, episode_metrics


def replay(m: TaskManifest, turns: Sequence[Mapping[str, Any]], *, guard: bool) -> Episode:
    ep = Episode(m, guard=guard)
    for turn in turns:
        for i, call in enumerate(turn["calls"]):
            if ep.finished:
                break
            execute(ep, m.tool_surface, ToolCall(call["name"], call["args"], f"r{i}"))
    return ep


def regrade(m: TaskManifest, turns: Sequence[Mapping[str, Any]], *, guard: bool) -> EpisodeMetrics:
    return episode_metrics(replay(m, turns, guard=guard))
