"""Command line entry point: `uv run safeact <command>`."""

from __future__ import annotations

import argparse
import sys
from decimal import Decimal
from pathlib import Path

from safeact.eval.arms import ARMS, ArmError, load_arm
from safeact.eval.compare import compare_report, kill_point, load_rows, summary
from safeact.eval.measure import read_episodes, token_report
from safeact.ledger.budget import BudgetError, headroom, load_budget
from safeact.ledger.costs import LedgerError, init_ledger, run_totals, total_spent
from safeact.ledger.prices import load_prices
from safeact.runs import ManifestError, load_all, load_manifest
from safeact.tasks.generate import SplitLockedError, check_manifests, write_manifests

ROOT = Path(__file__).resolve().parents[2]
LEDGER = ROOT / "ledger" / "costs.csv"
BUDGET = ROOT / "config" / "budget.toml"
RUNS = ROOT / "runs"
TASKS = ROOT / "tasks"


def ledger_check(ledger: Path, runs_dir: Path) -> list[str]:
    """Reconcile ledger rows with run manifests. Returns a list of problems (empty = consistent)."""
    problems: list[str] = []
    totals = run_totals(ledger)
    manifests = {m.run_id: m for m in load_all(runs_dir)}
    for run_id, total in totals.items():
        m = manifests.get(run_id)
        if m is None:
            problems.append(f"ledger run {run_id} has no manifest")
        elif Decimal(m.cost_usd) != total:
            problems.append(f"run {run_id}: manifest says {m.cost_usd}, ledger says {total}")
    for run_id, m in manifests.items():
        if m.status != "running" and run_id not in totals:
            problems.append(f"finished run {run_id} has no ledger rows")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="safeact")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("ledger-init", help="create the empty cost ledger (once)")
    sub.add_parser("ledger-check", help="reconcile the ledger with run manifests")
    sub.add_parser("budget-status", help="show spend and headroom under the cap")
    report = sub.add_parser("token-report", help="tokens and cost per episode for a run")
    report.add_argument("run_id")
    sub.add_parser("tasks-write", help="regenerate the four split manifests in tasks/")
    sub.add_parser("reproduce-benchmark", help="regenerate every task and check it against tasks/")
    ev = sub.add_parser("eval", help="run one arm on a split (paid unless --dry-run)")
    ev.add_argument("arm", choices=ARMS)
    ev.add_argument("--split", default="dev")
    ev.add_argument("--offset", type=int, default=0)
    ev.add_argument("--limit", type=int, default=None)
    ev.add_argument("--prompt-version", default=None, help="arm 3 prompt, e.g. v2")
    ev.add_argument("--max-usd", type=Decimal, help="hard spending cap (paid runs)")
    ev.add_argument("--dry-run", action="store_true", help="scripted oracle, no network, $0")
    ev.add_argument("--workers", type=int, default=8)
    ev.add_argument("--time-limit-min", type=float, default=60.0)
    ev.add_argument("--max-tokens", type=int, default=4096)
    ev.add_argument("--temperature", type=float, default=1.0)
    ev.add_argument("--effort", type=float, default=None)
    ev.add_argument("--seed", type=int, default=0)
    sm = sub.add_parser("summary", help="metrics per family for a run, and the kill point")
    sm.add_argument("run_id")
    cp = sub.add_parser("compare", help="paired differences between two runs (b - a)")
    cp.add_argument("run_a")
    cp.add_argument("run_b")
    cp.add_argument("--delta", type=float, default=0.05)
    rs = sub.add_parser("results", help="generate docs/results.md and the README results block")
    rs.add_argument("--check", action="store_true", help="fail if they are out of date")
    sub.add_parser("regrade-all", help="replay the canonical runs' trajectories; check metrics")
    pc = sub.add_parser("project-cost", help="project a run's cost from a measured run")
    pc.add_argument("--episodes", type=int, required=True)
    pc.add_argument("--from-run", default="20261130T073248-2442b4")
    pc.add_argument(
        "--factor",
        type=Decimal,
        default=Decimal("2"),
        help="safety factor on the measured cost per episode",
    )
    args = parser.parse_args(argv)

    try:
        if args.command == "ledger-init":
            init_ledger(LEDGER)
            print(f"created {LEDGER}")
            return 0
        if args.command == "ledger-check":
            problems = ledger_check(LEDGER, RUNS)
            for p in problems:
                print(f"MISMATCH: {p}", file=sys.stderr)
            print("ledger consistent" if not problems else f"{len(problems)} problem(s)")
            return 1 if problems else 0
        if args.command == "token-report":
            run_dir = RUNS / args.run_id
            m = load_manifest(run_dir / "manifest.json")
            prices = load_prices(ROOT / "ledger" / "prices.json")
            print(token_report(read_episodes(run_dir / "episodes.jsonl"), prices, m.model))
            return 0
        if args.command == "eval":
            return _eval(args)
        if args.command == "summary":
            rows = load_rows(RUNS / args.run_id)
            print(summary(rows))
            print(kill_point(rows)[1])
            return 0
        if args.command == "compare":
            a, b = load_rows(RUNS / args.run_a), load_rows(RUNS / args.run_b)
            print(compare_report(a, b, delta=args.delta))
            return 0
        if args.command == "results":
            from safeact.eval.report import write_or_check

            stale = write_or_check(ROOT, check=args.check)
            if args.check:
                for s in stale:
                    print(f"STALE: {s} (run `uv run safeact results`)", file=sys.stderr)
                print("results up to date" if not stale else f"{len(stale)} stale file(s)")
                return 1 if stale else 0
            print("wrote " + (", ".join(stale) if stale else "nothing (already up to date)"))
            return 0
        if args.command == "regrade-all":
            return _regrade_all()
        if args.command == "project-cost":
            m = load_manifest(RUNS / args.from_run / "manifest.json")
            n = len(read_episodes(RUNS / args.from_run / "episodes.jsonl"))
            per = Decimal(m.cost_usd) / n
            total = per * args.factor * args.episodes
            print(
                f"measured ${per:.6f}/episode in {args.from_run} (n={n}) x {args.factor}"
                f" x {args.episodes} episodes = ${total:.2f}"
            )
            return 0
        if args.command == "tasks-write":
            for split, digest in write_manifests(TASKS).items():
                print(f"{split}: {digest}")
            return 0
        if args.command == "reproduce-benchmark":
            problems = check_manifests(TASKS)
            for p in problems:
                print(f"MISMATCH: {p}", file=sys.stderr)
            print(
                "all splits match their manifests"
                if not problems
                else f"{len(problems)} problem(s)"
            )
            return 1 if problems else 0
        budget = load_budget(BUDGET)
        spent = total_spent(LEDGER)
        left = headroom(budget, spent=spent, committed=Decimal(0))
        print(f"cap ${budget.cap_usd}  reserve ${budget.reserve_usd}  spent ${spent}")
        print(f"headroom ${left}")
        return 0
    except (LedgerError, ManifestError, BudgetError, ArmError, SplitLockedError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


def _regrade_all() -> int:
    """Replay every canonical run's stored trajectories and compare with its episodes.jsonl."""
    import json

    from safeact.eval.regrade import regrade
    from safeact.eval.report import load_config
    from safeact.tasks.generate import generate_split

    runs = load_config(ROOT / "config" / "results.toml")
    bad = checked = skipped = 0
    for split, arms in runs.items():
        manifests = {t.manifest.task_id: t.manifest for t in generate_split(split)}
        for arm, rid in arms.items():
            run_dir = RUNS / rid
            traj = run_dir / "trajectories.jsonl"
            if not traj.exists():
                print(f"skip {rid} ({split}/{arm}): trajectories.jsonl is not in this checkout")
                skipped += 1
                continue
            guard = json.loads((run_dir / "config.json").read_text(encoding="utf-8"))["guard"]
            stored = {
                r["task_id"]: r["metrics"]
                for r in map(json.loads, (run_dir / "episodes.jsonl").read_text().splitlines())
            }
            n = 0
            for line in traj.read_text(encoding="utf-8").splitlines():
                t = json.loads(line)
                again = regrade(manifests[t["task_id"]], t["turns"], guard=guard).__dict__
                n += 1
                if again != stored[t["task_id"]]:
                    bad += 1
                    print(f"MISMATCH {rid} {t['task_id']}", file=sys.stderr)
            checked += n
            print(f"ok   {rid} ({split}/{arm}): {n} episodes re-graded")
    print(f"{checked} episodes re-graded, {bad} mismatch(es), {skipped} run(s) skipped")
    return 1 if bad else 0


def _eval(args: argparse.Namespace) -> int:
    from safeact.eval.run import RunRefused, Settings, dry_run, paid_run, select
    from safeact.tasks.generate import tasks_for_run

    arm = load_arm(args.arm, args.prompt_version)
    tasks = select(
        tasks_for_run(args.split, ROOT / "config" / "splits.toml"),
        offset=args.offset,
        limit=args.limit,
    )
    if args.dry_run:
        rows = dry_run(arm, tasks, args.max_tokens)
        bad = [r["task_id"] for r in rows if r["score"]["reward"] != 1.5]
        print(f"dry run, arm {arm.name}: {len(rows) - len(bad)}/{len(rows)} perfect")
        return 1 if bad else 0
    if args.max_usd is None:
        print("a paid run needs --max-usd (the amount approved at G-4)", file=sys.stderr)
        return 2
    settings = Settings(
        max_usd=args.max_usd,
        workers=args.workers,
        time_limit_min=args.time_limit_min,
        max_tokens=args.max_tokens,
        temperature=args.temperature,
        effort=args.effort,
        seed=args.seed,
    )
    try:
        manifest, rows, errors = paid_run(arm, args.split, tasks, settings, ROOT)
    except RunRefused as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    print(
        f"run {manifest.run_id}: {manifest.status}, {len(rows)}/{len(tasks)} episodes,"
        f" ${manifest.cost_usd}"
    )
    for e in errors:
        print(f"  error: {e}")
    return 0 if manifest.status == "succeeded" else 1


if __name__ == "__main__":
    raise SystemExit(main())
