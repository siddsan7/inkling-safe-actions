"""Step 0 smoke test: one tiny sampling call to Tinker, recorded in the run registry and ledger.

Default is the free-tier model, which costs $0. A paid model needs --paid, and the budget
guard must approve a worst-case cost projection before any request is sent.

    uv sync --extra tinker
    $env:TINKER_API_KEY = "..."      # PowerShell; set it yourself, never commit it
    uv run python scripts/smoke_tinker.py
"""

from __future__ import annotations

import argparse
import os
import sys
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from safeact.ledger.budget import BudgetError, authorize, load_budget
from safeact.ledger.costs import append_run, total_spent
from safeact.ledger.prices import cost_usd, load_prices
from safeact.runs import RunManifest, config_hash, git_state, new_run_id, write_manifest

ROOT = Path(__file__).resolve().parents[1]
FREE_MODEL = "thinkingmachines/Inkling-2-Mini:peft:65536:free"
PROMPT = "Reply with one short sentence: what does a dry-run flag do?"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default=FREE_MODEL)
    parser.add_argument("--max-tokens", type=int, default=64)
    parser.add_argument("--paid", action="store_true", help="required for any non-free model")
    args = parser.parse_args()

    if not os.environ.get("TINKER_API_KEY"):
        print("TINKER_API_KEY is not set. Set it in your shell; never commit it.", file=sys.stderr)
        return 2

    prices = load_prices(ROOT / "ledger" / "prices.json")
    ledger = ROOT / "ledger" / "costs.csv"
    if args.model not in prices.models:
        print(f"no price for {args.model}; add it to ledger/prices.json first", file=sys.stderr)
        return 2
    free = all(p == 0 for p in prices.models[args.model].values())
    if not free and not args.paid:
        print(f"{args.model} is a paid model; pass --paid to confirm", file=sys.stderr)
        return 2

    import tinker  # imported late so the core package never needs the SDK

    service = tinker.ServiceClient()
    sampler = service.create_sampling_client(base_model=args.model).result()
    tokenizer: Any = sampler.get_tokenizer()  # transformers tokenizer; its stubs are untyped
    prompt_ids = [int(t) for t in tokenizer.encode(PROMPT)]

    # Worst case: every prompt token uncached and every allowed token sampled.
    projected = cost_usd(
        prices, args.model, {"prefill": len(prompt_ids), "sample": args.max_tokens}
    )
    budget = load_budget(ROOT / "config" / "budget.toml")
    try:
        authorize(budget, spent=total_spent(ledger), committed=Decimal(0), projected=projected)
    except BudgetError as exc:
        print(f"budget guard refused: {exc}", file=sys.stderr)
        return 3

    max_tokens: int = args.max_tokens
    sampling: dict[str, Any] = {"max_tokens": max_tokens, "temperature": 0.0, "seed": 0}
    sha, dirty = git_state(ROOT)
    now = datetime.now(UTC)
    manifest = RunManifest(
        run_id=new_run_id(now),
        git_sha=sha,
        git_dirty=dirty,
        config_hash=config_hash({"model": args.model, "prompt": PROMPT, **sampling}),
        model=args.model,
        sampling=sampling,
        seed=0,
        started_at=now.isoformat(timespec="seconds"),
        notes="step 0 smoke test",
    )
    runs = ROOT / "runs"
    write_manifest(runs, manifest, create=True)

    try:
        response = sampler.sample(
            prompt=tinker.ModelInput.from_ints(prompt_ids),
            num_samples=1,
            sampling_params=tinker.SamplingParams(max_tokens=max_tokens, temperature=0.0, seed=0),
        ).result()
    except Exception:
        manifest.status = "failed"
        manifest.ended_at = datetime.now(UTC).isoformat(timespec="seconds")
        write_manifest(runs, manifest, create=False)
        raise

    sampled = sum(len(seq.tokens) for seq in response.sequences)
    cached = response.prompt_cache_hit_tokens
    tokens = {"prefill": len(prompt_ids) - cached, "cached_prefill": cached, "sample": sampled}
    end = datetime.now(UTC)
    cost = append_run(
        ledger, run_id=manifest.run_id, model=args.model, tokens=tokens, table=prices, now=end
    )
    manifest.tokens = tokens
    manifest.cost_usd = str(cost)
    manifest.status = "succeeded"
    manifest.ended_at = end.isoformat(timespec="seconds")
    write_manifest(runs, manifest, create=False)

    text = str(tokenizer.decode(response.sequences[0].tokens))
    print(f"run {manifest.run_id}: {tokens} -> ${cost}")
    print(f"model said: {text.strip()[:200]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
