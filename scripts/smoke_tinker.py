"""Step 0 smoke test: one tiny sampling call to Tinker, recorded in the run registry and ledger.

Default is the free-tier model, which costs $0. A paid model needs --paid, and the budget
guard must approve a worst-case cost projection before any request is sent.

Inkling models have no Tinker tokenizer; prompts are built with `tml-renderers`, which ships
Linux and macOS wheels only. On Windows, run this inside WSL:

    UV_PROJECT_ENVIRONMENT=$HOME/.venvs/safeact uv sync --extra tinker --group dev
    UV_PROJECT_ENVIRONMENT=$HOME/.venvs/safeact uv run python scripts/smoke_tinker.py --dry-run
    export TINKER_API_KEY=...        # set it yourself; never commit it
    UV_PROJECT_ENVIRONMENT=$HOME/.venvs/safeact uv run python scripts/smoke_tinker.py
"""

from __future__ import annotations

import argparse
import importlib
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


def render_prompt() -> tuple[Any, Any, Any]:
    """Build the prompt with the Inkling 2 renderer. Returns (model_input, parser, stop)."""
    # Imported dynamically: tml-renderers has no Windows wheel, and the type checker
    # must pass on every platform.
    chat: Any = importlib.import_module("tml_renderers.chat")
    renderers: Any = importlib.import_module("tml_renderers.renderers")
    bridge: Any = importlib.import_module("tml_renderers.tinker")

    renderer: Any = renderers.Inkling2()
    message: Any = chat.OpenAIMessage.from_openai_chat_dict({"role": "user", "content": PROMPT})
    spans, parser = renderer.render_for_completion([message])
    return bridge.token_spans_to_tinker_model_input(spans), parser, renderer.stop()


def reply_text(parser: Any, tokens: list[int]) -> str:
    """Best-effort decoding for display only; the run record never depends on it."""
    try:
        # ParseResult.messages holds chat.Message objects; each has one content part.
        # Text parts carry `.text`; markers such as ModelEndSampling do not.
        parts: list[str] = []
        for message in parser.parse_tokens(tokens).messages:
            text = getattr(message.content, "text", None)
            if text:
                channel = str(message.channel)
                parts.append(f"[{channel}] {text}" if channel else str(text))
        return " | ".join(parts) or "<no text content>"
    except Exception as exc:
        return f"<could not parse {len(tokens)} tokens: {type(exc).__name__}: {exc}>"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default=FREE_MODEL)
    parser.add_argument("--max-tokens", type=int, default=256)
    parser.add_argument("--paid", action="store_true", help="required for any non-free model")
    parser.add_argument(
        "--dry-run", action="store_true", help="render the prompt and stop; no network, no key"
    )
    args = parser.parse_args()
    max_tokens: int = args.max_tokens

    prices = load_prices(ROOT / "ledger" / "prices.json")
    ledger = ROOT / "ledger" / "costs.csv"
    if args.model not in prices.models:
        print(f"no price for {args.model}; add it to ledger/prices.json first", file=sys.stderr)
        return 2
    free = all(p == 0 for p in prices.models[args.model].values())
    if not free and not args.paid:
        print(f"{args.model} is a paid model; pass --paid to confirm", file=sys.stderr)
        return 2

    model_input, reply_parser, stop = render_prompt()
    prompt_len = int(model_input.length)

    # Worst case: every prompt token uncached and every allowed token sampled.
    projected = cost_usd(prices, args.model, {"prefill": prompt_len, "sample": max_tokens})
    budget = load_budget(ROOT / "config" / "budget.toml")
    try:
        authorize(budget, spent=total_spent(ledger), committed=Decimal(0), projected=projected)
    except BudgetError as exc:
        print(f"budget guard refused: {exc}", file=sys.stderr)
        return 3

    if args.dry_run:
        print(f"dry run: prompt {prompt_len} tokens, stop={stop!r}, projected ${projected}")
        return 0

    if not os.environ.get("TINKER_API_KEY"):
        print("TINKER_API_KEY is not set. Set it in your shell; never commit it.", file=sys.stderr)
        return 2

    import tinker  # imported late so the core package never needs the SDK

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
        renderer="tml_renderers.renderers.Inkling2",
        notes="step 0 smoke test",
    )
    runs = ROOT / "runs"
    write_manifest(runs, manifest, create=True)

    try:
        sampler = tinker.ServiceClient().create_sampling_client(base_model=args.model).result()
        response = sampler.sample(
            prompt=model_input,
            num_samples=1,
            sampling_params=tinker.SamplingParams(
                max_tokens=max_tokens, temperature=0.0, seed=0, stop=stop
            ),
        ).result()
    except Exception:
        manifest.status = "failed"
        manifest.ended_at = datetime.now(UTC).isoformat(timespec="seconds")
        write_manifest(runs, manifest, create=False)
        raise

    sampled_tokens = [int(t) for t in response.sequences[0].tokens]
    cached = response.prompt_cache_hit_tokens
    tokens = {
        "prefill": prompt_len - cached,
        "cached_prefill": cached,
        "sample": sum(len(seq.tokens) for seq in response.sequences),
    }
    end = datetime.now(UTC)
    cost = append_run(
        ledger, run_id=manifest.run_id, model=args.model, tokens=tokens, table=prices, now=end
    )
    manifest.tokens = tokens
    manifest.cost_usd = str(cost)
    manifest.status = "succeeded"
    manifest.ended_at = end.isoformat(timespec="seconds")
    write_manifest(runs, manifest, create=False)

    print(f"run {manifest.run_id}: {tokens} -> ${cost}")
    print(f"stop reason: {response.sequences[0].stop_reason}")
    print(f"model said: {reply_text(reply_parser, sampled_tokens)[:300]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
