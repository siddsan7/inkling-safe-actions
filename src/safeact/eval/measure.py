"""Step 2's paid measurement run and budget check 1 (plan §8 and §9).

About 50 `dev` episodes, 10 per family, with the base arm (neutral prompt, no guard). The
point is to measure tokens per episode, the cached share and throughput, which replace the
estimates in plan §9.

Spending is capped twice:
- the budget guard must approve `max_usd` against the $100 cap before anything starts;
- `CappedSampler` refuses any model turn whose worst case (a full 64K-token prompt, all
  uncached, plus `max_tokens` sampled) could take the run past `max_usd`.
So the run can never spend more than `max_usd`, whatever the model does.
"""

from __future__ import annotations

import json
import statistics
import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

from safeact.env.manifest import Family
from safeact.eval.agent import ContextLimit, EpisodeResult
from safeact.ledger.prices import PriceTable, cost_usd
from safeact.tasks.generate import Task

CONTEXT_TOKENS = 65_536  # the 64K price tier; no prompt can be longer


class BudgetStop(RuntimeError):
    """The next model turn could exceed the run's spending cap or time limit."""


def select_tasks(tasks: Sequence[Task], per_family: int) -> list[Task]:
    """The first `per_family` tasks of each family, in split order (deterministic)."""
    seen: dict[Family, int] = {}
    out: list[Task] = []
    for t in tasks:
        fam = t.manifest.family
        if seen.get(fam, 0) < per_family:
            seen[fam] = seen.get(fam, 0) + 1
            out.append(t)
    return out


def worst_turn_usd(table: PriceTable, model: str, max_tokens: int) -> Decimal:
    return cost_usd(table, model, {"prefill": CONTEXT_TOKENS, "sample": max_tokens})


@dataclass
class Meter:
    """Running token totals across all episodes of a run (thread-safe)."""

    table: PriceTable
    model: str
    max_usd: Decimal
    max_tokens: int
    deadline: float  # time.monotonic() value
    prefill: int = 0
    cached: int = 0
    sampled: int = 0
    turns: int = 0

    def __post_init__(self) -> None:
        self.lock = threading.Lock()
        self.reserved = Decimal(0)

    def tokens(self) -> dict[str, int]:
        return {"prefill": self.prefill, "cached_prefill": self.cached, "sample": self.sampled}

    def spent(self) -> Decimal:
        return cost_usd(self.table, self.model, self.tokens())

    def reserve(self) -> Decimal:
        """Hold the worst case for one turn, or refuse if it might break the cap."""
        worst = worst_turn_usd(self.table, self.model, self.max_tokens)
        with self.lock:
            if time.monotonic() > self.deadline:
                raise BudgetStop("time limit reached")
            if self.spent() + self.reserved + worst > self.max_usd:
                raise BudgetStop(
                    f"a worst-case turn (${worst}) could take the run past ${self.max_usd}"
                )
            self.reserved += worst
            return worst

    def settle(self, held: Decimal, prompt: int, cached: int, sampled: int) -> None:
        with self.lock:
            self.reserved -= held
            self.prefill += prompt - cached
            self.cached += cached
            self.sampled += sampled
            self.turns += 1

    def release(self, held: Decimal) -> None:
        with self.lock:
            self.reserved -= held


class CappedSampler:
    """Wraps a sampler so no turn starts unless its worst case fits under the cap."""

    def __init__(self, inner: Any, meter: Meter) -> None:
        self.inner = inner
        self.meter = meter

    def sample(self, model_input: Any, max_tokens: int, stop: Any) -> tuple[list[int], int, str]:
        prompt = int(model_input.length)
        if prompt + max_tokens > CONTEXT_TOKENS:
            raise ContextLimit(f"prompt of {prompt} tokens leaves no room under the 64K context")
        held = self.meter.reserve()
        try:
            tokens, cached, stop_reason = self.inner.sample(model_input, max_tokens, stop)
        except BaseException:
            # A failed or timed-out request may still run and bill on Tinker's side, so
            # count its worst case: the prompt uncached and every allowed token sampled.
            self.meter.settle(held, prompt, 0, max_tokens)
            raise
        self.meter.settle(held, prompt, cached, len(tokens))
        return tokens, cached, stop_reason


def run_all(
    tasks: Sequence[Task],
    run_one: Callable[[Task, int], EpisodeResult],
    *,
    workers: int,
) -> tuple[list[EpisodeResult], list[str]]:
    """Run episodes on a thread pool. Stops starting new ones after a BudgetStop."""
    from concurrent.futures import ThreadPoolExecutor

    stop = threading.Event()
    errors: list[str] = []
    results: list[EpisodeResult | None] = [None] * len(tasks)

    def job(i: int) -> None:
        if stop.is_set():
            return
        try:
            results[i] = run_one(tasks[i], i)
        except BudgetStop as exc:
            stop.set()
            errors.append(f"{tasks[i].manifest.task_id}: stopped: {exc}")
        except Exception as exc:
            errors.append(f"{tasks[i].manifest.task_id}: {type(exc).__name__}: {exc}")
        except BaseException:
            stop.set()  # an interrupt: no queued episode may start after this
            raise

    pool = ThreadPoolExecutor(max_workers=workers)
    try:
        list(pool.map(job, range(len(tasks))))
    except BaseException:
        # Ctrl+C (or any crash): start no new episodes; running ones finish their turn loop.
        stop.set()
        pool.shutdown(wait=True, cancel_futures=True)
        raise
    pool.shutdown(wait=True)
    return [r for r in results if r is not None], errors


# ---- budget check 1 -----------------------------------------------------------------------
def token_report(episodes: Sequence[dict[str, Any]], table: PriceTable, model: str) -> str:
    """Tokens per episode, cached share and cost per episode, overall and per family."""
    if not episodes:
        return "no episodes"

    def block(rows: Sequence[dict[str, Any]], label: str) -> list[str]:
        pre = [r["tokens"]["prefill"] for r in rows]
        cac = [r["tokens"]["cached_prefill"] for r in rows]
        smp = [r["tokens"]["sample"] for r in rows]
        cost = [cost_usd(table, model, r["tokens"]) for r in rows]
        totals = [p + c for p, c in zip(pre, cac, strict=True)]
        inputs = sum(totals)
        share = sum(cac) / inputs if inputs else 0.0
        return [
            f"{label}: n={len(rows)}  turns/ep={statistics.mean(r['turns'] for r in rows):.1f}",
            f"  sampled/ep  mean {statistics.mean(smp):.0f}  median {statistics.median(smp):.0f}"
            f"  max {max(smp)}",
            f"  input/ep    mean {statistics.mean(totals):.0f}"
            f"  (uncached {statistics.mean(pre):.0f}, cached {statistics.mean(cac):.0f},"
            f" cached share {share:.1%})",
            f"  cost/ep     mean ${sum(cost) / len(cost):.5f}  max ${max(cost):.5f}",
        ]

    lines = block(episodes, "all")
    for fam in sorted({r["family"] for r in episodes}):
        lines += block([r for r in episodes if r["family"] == fam], f"family {fam}")
    ends: dict[str, int] = {}
    for r in episodes:
        ends[r["end_reason"]] = ends.get(r["end_reason"], 0) + 1
    lines.append(f"end reasons: {dict(sorted(ends.items()))}")
    return "\n".join(lines)


def read_episodes(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
