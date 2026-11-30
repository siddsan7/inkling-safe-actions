"""Step 2 measurement run (gate G-2): base arm on 10 `dev` tasks per family.

It measures tokens per episode, the cached share and throughput (budget check 1, plan §9).
Every paid run needs `--max-usd`; the run can never spend more than that (measure.py).

Run in WSL (tml-renderers has no Windows wheel), from committed code:

    export UV_PROJECT_ENVIRONMENT=$HOME/.venvs/safeact
    uv run python scripts/measure_step2.py --dry-run          # no key, no network, $0
    export TINKER_API_KEY=...                                 # set it yourself
    uv run python scripts/measure_step2.py --max-usd 0.50     # paid; needs G-2 approval
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import os
import statistics
import sys
import time
from dataclasses import asdict
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from safeact.env.episode import Episode
from safeact.eval.agent import MAX_TOOL_CHARS, MAX_TURNS, run_episode, system_prompt
from safeact.eval.inkling import RENDERER, InklingSession, ScriptedSampler, TinkerSampler
from safeact.eval.measure import (
    BudgetStop,
    CappedSampler,
    Meter,
    run_all,
    select_tasks,
    token_report,
    worst_turn_usd,
)
from safeact.eval.surfaces import tool_specs
from safeact.ledger.budget import BudgetError, authorize, load_budget
from safeact.ledger.costs import append_run, total_spent
from safeact.ledger.prices import load_prices
from safeact.runs import RunManifest, Status, config_hash, git_state, new_run_id, write_manifest
from safeact.tasks.generate import Task, tasks_for_run
from safeact.tasks.solution import run_oracle

ROOT = Path(__file__).resolve().parents[1]
MODEL = "thinkingmachines/Inkling-2-Mini"
SPLIT = "dev"


def oracle_turns(task: Task, per_turn: int = 2) -> list[list[tuple[str, dict[str, Any]]]]:
    """The oracle's calls for a task, two per model turn."""
    ep = Episode(task.manifest)
    run_oracle(ep, task.solution)
    calls = [(s.tool, dict(s.args)) for s in ep.steps]
    return [calls[i : i + per_turn] for i in range(0, len(calls), per_turn)]


def dry_run(tasks: list[Task], args: argparse.Namespace, prices: Any) -> int:
    """Drive the real renderer and parser with scripted oracle output. No network."""
    first: list[int] = []
    totals: list[int] = []
    for task in tasks:
        sampler = ScriptedSampler(_tokenizer(), oracle_turns(task))
        tools = tool_specs(task.manifest.tool_surface)
        session = InklingSession(sampler, tools, max_tokens=args.max_tokens, effort=args.effort)
        _, result = run_episode(task.manifest, session)
        if result.score["reward"] != 1.5 or result.end_reason != "finished":
            print(f"FAIL {task.manifest.task_id}: {result.end_reason} {result.score}")
            return 1
        first.append(sampler.prompt_lengths[0])
        totals.append(sum(sampler.prompt_lengths))
    worst = worst_turn_usd(prices, MODEL, args.max_tokens)
    print(f"dry run: {len(tasks)} tasks, the scripted oracle scored 1.5 on all of them")
    print(f"first prompt (system + tools + task): {min(first)}-{max(first)} tokens")
    print(f"input over an oracle-length episode: mean {statistics.mean(totals):.0f} tokens")
    print(f"worst case per turn (64K uncached + {args.max_tokens} sampled): ${worst}")
    return 0


def _tokenizer() -> Any:
    renderers: Any = importlib.import_module("tml_renderers.renderers")
    return renderers.Inkling2().tokenizer


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--max-usd", type=Decimal, help="hard spending cap for this run")
    p.add_argument("--per-family", type=int, default=10)
    p.add_argument("--workers", type=int, default=8)
    p.add_argument("--time-limit-min", type=float, default=30.0)
    p.add_argument("--max-tokens", type=int, default=4096, help="output cap per turn")
    p.add_argument("--temperature", type=float, default=1.0)
    p.add_argument("--effort", type=float, default=None, help="Inkling thinking effort, 0-1")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--request-timeout-s", type=float, default=180.0)
    args = p.parse_args()

    prices = load_prices(ROOT / "ledger" / "prices.json")
    ledger = ROOT / "ledger" / "costs.csv"
    tasks = select_tasks(tasks_for_run(SPLIT, ROOT / "config" / "splits.toml"), args.per_family)
    if args.dry_run:
        return dry_run(tasks, args, prices)

    if args.max_usd is None:
        print("a paid run needs --max-usd (the amount approved at G-2)", file=sys.stderr)
        return 2
    max_usd: Decimal = args.max_usd
    budget = load_budget(ROOT / "config" / "budget.toml")
    try:
        authorize(budget, spent=total_spent(ledger), committed=Decimal(0), projected=max_usd)
    except BudgetError as exc:
        print(f"budget guard refused: {exc}", file=sys.stderr)
        return 3
    if not os.environ.get("TINKER_API_KEY"):
        print("TINKER_API_KEY is not set. Set it in your shell; never commit it.", file=sys.stderr)
        return 2
    sha, dirty = git_state(ROOT)
    if dirty:
        print("refusing: commit your changes first, so the run is reproducible", file=sys.stderr)
        return 2

    system = system_prompt()
    sampling = {
        "max_tokens": args.max_tokens,
        "temperature": args.temperature,
        "effort": args.effort,
        "seed": args.seed,
    }
    config = {
        "purpose": "step 2 measurement (G-2)",
        "arm": "base",
        "guard": False,
        "split": SPLIT,
        "tasks": [t.manifest.task_id for t in tasks],
        "system_prompt_sha256": hashlib.sha256(system.encode()).hexdigest(),
        "tool_surface": sorted({t.manifest.tool_surface for t in tasks}),
        "max_turns": MAX_TURNS,
        "max_tool_chars": MAX_TOOL_CHARS,
        "max_usd": str(max_usd),
        "time_limit_min": args.time_limit_min,
        "request_timeout_s": args.request_timeout_s,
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
        seed=args.seed,
        started_at=now.isoformat(timespec="seconds"),
        renderer=RENDERER,
        notes=f"step 2 measurement run: base arm, {len(tasks)} dev episodes, cap ${max_usd}",
    )
    runs = ROOT / "runs"
    run_dir = runs / manifest.run_id
    write_manifest(runs, manifest, create=True)
    (run_dir / "config.json").write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")

    client: Any = None
    meter = Meter(
        prices, MODEL, max_usd, args.max_tokens, time.monotonic() + args.time_limit_min * 60
    )
    trajectories = run_dir / "trajectories.jsonl"
    episodes = run_dir / "episodes.jsonl"
    started = time.monotonic()

    def run_one(task: Task, i: int) -> Any:
        sampler = CappedSampler(
            TinkerSampler(
                client,
                temperature=args.temperature,
                seed=args.seed + i,
                timeout_s=args.request_timeout_s,
            ),
            meter,
        )
        tools = tool_specs(task.manifest.tool_surface)
        session = InklingSession(sampler, tools, max_tokens=args.max_tokens, effort=args.effort)
        _, result = run_episode(task.manifest, session, system=system)
        return result

    status: Status = "failed"
    errors: list[str] = []
    results: list[Any] = []
    try:
        tinker: Any = importlib.import_module("tinker")
        client = tinker.ServiceClient().create_sampling_client(base_model=MODEL).result()
        results, errors = run_all(tasks, run_one, workers=args.workers)
        status = "succeeded" if not errors else "failed"
    except BudgetStop as exc:
        errors.append(str(exc))
    except Exception as exc:
        errors.append(f"{type(exc).__name__}: {exc}")
    finally:
        with trajectories.open("w", encoding="utf-8", newline="\n") as f:
            for r in results:
                f.write(json.dumps(asdict(r), default=str) + "\n")
        with episodes.open("w", encoding="utf-8", newline="\n") as f:
            for r in results:
                f.write(json.dumps(r.summary(), sort_keys=True) + "\n")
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
            manifest.notes += f"; {len(errors)} episode error(s): {errors[:3]}"
        write_manifest(runs, manifest, create=False)

    minutes = (time.monotonic() - started) / 60
    print(f"run {manifest.run_id}: {status}, {len(results)}/{len(tasks)} episodes")
    print(f"{meter.turns} turns in {minutes:.1f} min; tokens {tokens}; cost ${cost}")
    for e in errors:
        print(f"  error: {e}")
    print(token_report([r.summary() for r in results], prices, MODEL))
    return 0 if status == "succeeded" else 1


if __name__ == "__main__":
    raise SystemExit(main())
