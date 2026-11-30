"""Command line entry point: `uv run safeact <command>`."""

from __future__ import annotations

import argparse
import sys
from decimal import Decimal
from pathlib import Path

from safeact.eval.measure import read_episodes, token_report
from safeact.ledger.budget import BudgetError, headroom, load_budget
from safeact.ledger.costs import LedgerError, init_ledger, run_totals, total_spent
from safeact.ledger.prices import load_prices
from safeact.runs import ManifestError, load_all, load_manifest
from safeact.tasks.generate import check_manifests, write_manifests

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
    except (LedgerError, ManifestError, BudgetError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
