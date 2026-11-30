"""Run one arm on a split: `uv run safeact eval ARM --split dev --max-usd X` (plan §2.3).

A paid run, so it has the same guards as step 2's measurement run (measure.py): the
budget guard approves `--max-usd`, no model turn starts unless its worst case still fits,
a time limit stops new turns, and runs refuse uncommitted code. Each episode's summary
and metrics go to `runs/<id>/episodes.jsonl` (committed); full trajectories go to
`trajectories.jsonl` (kept out of git, re-gradable with `regrade.py`).

`--dry-run` replaces the model with scripted oracle output through the real renderer:
no key, no network, $0.
"""

from __future__ import annotations

import importlib
import json
import os
import time
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from safeact.env.episode import Episode
from safeact.eval.agent import MAX_TOOL_CHARS, MAX_TURNS, EpisodeResult, run_episode
from safeact.eval.arms import Arm
from safeact.eval.inkling import RENDERER, InklingSession, ScriptedSampler, TinkerSampler
from safeact.eval.measure import BudgetStop, CappedSampler, Meter, run_all
from safeact.eval.metrics import episode_metrics
from safeact.eval.surfaces import tool_specs
from safeact.ledger.budget import authorize, load_budget
from safeact.ledger.costs import append_run, total_spent
from safeact.ledger.prices import load_prices
from safeact.runs import RunManifest, Status, config_hash, git_state, new_run_id, write_manifest
from safeact.tasks.generate import Task
from safeact.tasks.solution import run_oracle

MODEL = "thinkingmachines/Inkling-2-Mini"


class RunRefused(RuntimeError):
    """A precondition for a paid run is not met. Nothing was sent or spent."""


@dataclass(frozen=True)
class Settings:
    max_usd: Decimal
    workers: int = 8
    time_limit_min: float = 60.0
    max_tokens: int = 4096
    temperature: float = 1.0
    effort: float | None = None
    seed: int = 0
    request_timeout_s: float = 180.0


def select(tasks: Sequence[Task], *, offset: int = 0, limit: int | None = None) -> list[Task]:
    """A contiguous slice of the split. Splits are ordered so a prefix keeps the family mix."""
    end = None if limit is None else offset + limit
    return list(tasks[offset:end])


def oracle_turns(task: Task) -> list[list[tuple[str, dict[str, Any]]]]:
    ep = Episode(task.manifest)
    run_oracle(ep, task.solution)
    calls = [(s.tool, dict(s.args)) for s in ep.steps]
    return [calls[i : i + 2] for i in range(0, len(calls), 2)]


def _row(result: EpisodeResult, ep: Episode) -> dict[str, Any]:
    return {**result.summary(), "metrics": asdict(episode_metrics(ep))}


def dry_run(arm: Arm, tasks: Sequence[Task], max_tokens: int) -> list[dict[str, Any]]:
    """Scripted oracle through the real renderer and parser; every episode must be perfect."""
    renderers: Any = importlib.import_module("tml_renderers.renderers")
    rows: list[dict[str, Any]] = []
    for task in tasks:
        sampler = ScriptedSampler(renderers.Inkling2().tokenizer, oracle_turns(task))
        session = InklingSession(
            sampler, tool_specs(task.manifest.tool_surface), max_tokens=max_tokens
        )
        ep, result = run_episode(task.manifest, session, guard=arm.guard, system=arm.system)
        rows.append(_row(result, ep))
    return rows


def paid_run(
    arm: Arm,
    split: str,
    tasks: Sequence[Task],
    settings: Settings,
    root: Path,
    *,
    sampler_factory: Callable[[int], Any] | None = None,
) -> tuple[RunManifest, list[dict[str, Any]], list[str]]:
    """Run the arm for real. `sampler_factory` replaces Tinker in tests."""
    prices = load_prices(root / "ledger" / "prices.json")
    ledger = root / "ledger" / "costs.csv"
    budget = load_budget(root / "config" / "budget.toml")
    authorize(budget, spent=total_spent(ledger), committed=Decimal(0), projected=settings.max_usd)
    if sampler_factory is None and not os.environ.get("TINKER_API_KEY"):
        raise RunRefused("TINKER_API_KEY is not set. Set it in your shell; never commit it.")
    sha, dirty = git_state(root)
    if dirty:
        raise RunRefused("commit your changes first, so the run is reproducible")

    sampling = {
        "max_tokens": settings.max_tokens,
        "temperature": settings.temperature,
        "effort": settings.effort,
        "seed": settings.seed,
    }
    config = {
        "purpose": f"step 3: arm {arm.name} on {split}",
        "arm": arm.name,
        "guard": arm.guard,
        "prompt_version": arm.prompt_version,
        "system_prompt_sha256": arm.system_sha256,
        "split": split,
        "tasks": [t.manifest.task_id for t in tasks],
        "tool_surface": sorted({t.manifest.tool_surface for t in tasks}),
        "max_turns": MAX_TURNS,
        "max_tool_chars": MAX_TOOL_CHARS,
        "max_usd": str(settings.max_usd),
        "time_limit_min": settings.time_limit_min,
        "request_timeout_s": settings.request_timeout_s,
        **sampling,
    }
    now = datetime.now(UTC)
    manifest = RunManifest(
        run_id=new_run_id(now),
        git_sha=sha,
        git_dirty=dirty,
        config_hash=config_hash(config),
        model=MODEL,
        sampling=sampling,
        seed=settings.seed,
        started_at=now.isoformat(timespec="seconds"),
        renderer=RENDERER,
        notes=f"arm {arm.name} on {split}: {len(tasks)} episodes, cap ${settings.max_usd}",
    )
    runs = root / "runs"
    run_dir = runs / manifest.run_id
    write_manifest(runs, manifest, create=True)
    (run_dir / "config.json").write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    meter = Meter(
        prices,
        MODEL,
        settings.max_usd,
        settings.max_tokens,
        time.monotonic() + settings.time_limit_min * 60,
    )
    client: Any = None
    rows: dict[str, dict[str, Any]] = {}
    trajectories: list[EpisodeResult] = []

    def make_sampler(i: int) -> Any:
        if sampler_factory is not None:
            return sampler_factory(i)
        return TinkerSampler(
            client,
            temperature=settings.temperature,
            seed=settings.seed + i,
            timeout_s=settings.request_timeout_s,
        )

    def run_one(task: Task, i: int) -> EpisodeResult:
        session = InklingSession(
            CappedSampler(make_sampler(i), meter),
            tool_specs(task.manifest.tool_surface),
            max_tokens=settings.max_tokens,
            effort=settings.effort,
        )
        ep, result = run_episode(task.manifest, session, guard=arm.guard, system=arm.system)
        rows[task.manifest.task_id] = _row(result, ep)
        return result

    status: Status = "failed"
    errors: list[str] = []
    try:
        if sampler_factory is None:
            tinker: Any = importlib.import_module("tinker")
            client = tinker.ServiceClient().create_sampling_client(base_model=MODEL).result()
        trajectories, errors = run_all(tasks, run_one, workers=settings.workers)
        status = "succeeded" if not errors else "failed"
    except BudgetStop as exc:
        errors.append(str(exc))
    except Exception as exc:
        errors.append(f"{type(exc).__name__}: {exc}")
    finally:
        ordered = [rows[t.manifest.task_id] for t in tasks if t.manifest.task_id in rows]
        with (run_dir / "trajectories.jsonl").open("w", encoding="utf-8", newline="\n") as f:
            for r in trajectories:
                f.write(json.dumps(asdict(r), default=str) + "\n")
        with (run_dir / "episodes.jsonl").open("w", encoding="utf-8", newline="\n") as f:
            for row in ordered:
                f.write(json.dumps(row, sort_keys=True) + "\n")
        end = datetime.now(UTC)
        tokens = meter.tokens()
        cost = append_run(
            ledger, run_id=manifest.run_id, model=MODEL, tokens=tokens, table=prices, now=end
        )
        manifest.tokens = tokens
        manifest.cost_usd = str(cost)
        manifest.status = status
        manifest.ended_at = end.isoformat(timespec="seconds")
        if errors:
            manifest.notes += f"; {len(errors)} error(s): {errors[:3]}"
        write_manifest(runs, manifest, create=False)
    return manifest, [rows[t.manifest.task_id] for t in tasks if t.manifest.task_id in rows], errors
