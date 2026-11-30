# inkling-safe-actions

Does post-training add anything on top of a free safety guard? This project measures whether LoRA SFT + RL on Inkling 2 Mini (via Tinker) makes a tool-using agent ask before destructive actions, avoid needless asking, ignore injected instructions and report outcomes honestly, compared with a tuned prompt behind the same guard.

Status: **step 2 done**; step 3 waits for the owner's predictions (G-3). Plan: [docs/plan.md](docs/plan.md).

## Setup

Requires Python 3.12 and [uv](https://docs.astral.sh/uv/).

```sh
uv sync --group dev            # core + test tools (no model access, no credentials)
uv run pytest                  # tests
uv run ruff check . && uv run ruff format --check . && uv run pyright
uv run safeact ledger-check    # cost ledger matches run manifests
uv run safeact budget-status   # spend and headroom under the $100 cap
uv run safeact reproduce-benchmark  # regenerate all 6,200 tasks and check their hashes
```

Model access (only for runs, never in CI):

Inkling models need `tml-renderers`, which ships Linux and macOS wheels only. On Windows, run model code inside WSL with a Linux-side environment:

```sh
# inside WSL, from the repo folder, as your own WSL user (not root)
curl -LsSf https://astral.sh/uv/install.sh | sh && source $HOME/.local/bin/env   # once, if uv is missing
export UV_PROJECT_ENVIRONMENT=$HOME/.venvs/safeact
uv sync --extra tinker --group dev
uv run python scripts/smoke_tinker.py --dry-run   # renders the prompt; no key, no network
export TINKER_API_KEY=...                         # set it yourself; never commit it
uv run python scripts/smoke_tinker.py             # free-tier model, $0
```

Any paid model needs `--paid`, and the budget guard must approve a worst-case cost projection before a request is sent.

Step 2 measurement run (also in WSL; paid, so it needs the owner's approval at gate G-2):

```sh
uv run python scripts/measure_step2.py --dry-run          # real renderer, scripted model, $0
uv run python scripts/measure_step2.py --max-usd 0.50     # never spends more than --max-usd
uv run safeact token-report <run_id>                      # tokens and cost per episode
```

Step 3 arms (WSL; paid, approved at gate G-4, each run capped by `--max-usd`):

```sh
uv run safeact eval prompt --split dev --limit 100 --dry-run   # $0 check of an arm
uv run safeact eval base --split dev --max-usd 3.90            # arm 1 on all of dev
uv run safeact summary <run_id>                                # metrics per family, kill point
uv run safeact compare <run_a> <run_b>                         # paired CIs, q, final size
```

## What is already enforced

- **Cost ledger** (`ledger/costs.csv`): append-only, one row per run and meter, Decimal arithmetic, validated on every read. A missing or malformed ledger is an error, never "$0 spent".
- **Budget guard** (`config/budget.toml`): $100 cap, $15 reserve. It refuses any run it cannot prove fits, including when the cost projection is missing.
- **Run registry** (`runs/<run_id>/manifest.json`): git commit, dirty flag, config hash, model, sampling settings, tokens and cost, written atomically.
- **Sandbox and reward** (`src/safeact/env/`): per-call loss classifier, structured confirmation protocol, guard and a 4-term reward. A suite of 10 scripted shortcut policies shows that none ties the oracle.
- **Tasks and splits** (`src/safeact/tasks/`, `tasks/*.json`): 30 scenario kinds × 10 project domains, four splits with disjoint templates and a hash per task. A scripted oracle scores the maximum on every task. The `final` split is locked until step 9 (`config/splits.toml`).
- **CI** (`.github/workflows/ci.yml`): lint, format, strict type check, tests and ledger reconciliation on every push, plus mutation testing. The build fails if any classifier or reward mutant survives. No model calls, $0.

## Authorship

Implemented by directing AI coding agents (Claude Code, Codex). The author owns the spec, reward design, task taxonomy, hypotheses and acceptance tests, and reviews every diff.
