# Build log

One entry per step, written when the step ends. Step definitions and acceptance tests live in [plan §8](../plan.md). Spend comes from `ledger/costs.csv`, never estimated here.

```
## Step N: name (start → end date)
- Branch / PR:
- Built:
- Acceptance tests: (command → result, e.g. "uv run pytest → 212 passed")
- Paid runs: (run IDs, ledger total for the step, running total / $100)
- Surprises / failures and fixes:
- Decisions made: (→ DECISIONS.md D-NNN)
- Owner actions raised: (→ OWNER.md)
```

---

## Step 0: skeleton (2026-11-28 → in progress)
- **Branch / PR:** `step0/skeleton`, [PR #2](https://github.com/siddsan7/inkling-safe-actions/pull/2), commit `cb2f0cf`.
- **Built** (per the README at that commit):
  - `uv` project
  - cost ledger (`ledger/costs.csv`)
  - fail-closed budget guard (`config/budget.toml`)
  - run registry
  - CI workflow
  - Tinker smoke-test script
- **Acceptance tests** (local, Windows, Python 3.12.10, at `cb2f0cf`):
  - `uv run ruff check .` → all checks passed
  - `uv run ruff format --check .` → 14 files already formatted
  - `uv run pyright` (strict) → 0 errors
  - `uv run pytest` → 47 passed
  - `uv run safeact ledger-check` → ledger consistent
  - `uv run safeact budget-status` → $0 spent, $85 headroom
- **CI** (GitHub Actions, ubuntu): [run 46221364066](https://github.com/siddsan7/inkling-safe-actions/actions/runs/46221364066) (push) and run 46221364410 (pull_request) → both success at `cb2f0cf`.
- **Smoke test:** not run. `TINKER_API_KEY` is not set, so `scripts/smoke_tinker.py` exits with code 2 and its message. No manifest yet. **Step 0 stays open until this passes.**
- **Paid runs:** none. Spent: $0 / $100.
- **Surprises / failures and fixes:**
  - The budget guard rejected `Decimal` amounts. Found by running `safeact budget-status`; fixed, and covered by the guard tests.
  - Python's `csv` module wrote CRLF line endings on Windows, which would change file hashes between Windows and CI. Fixed with LF output and `.gitattributes`; a test checks for it.
  - Pyright strict flagged deprecated Tinker usage (using the client future directly), so the script now calls `.result()` first.
- **Plan deviations** (in `cb2f0cf`):
  - The 50-episode paid measurement moved to step 2, because it needs real tasks.
  - `make` targets became `uv run safeact …`, since `make` isn't installed here.
  - Branch protection needs GitHub Pro or a public repo, so it's recorded as convention only.
- **Owner actions raised:** Tinker account and `TINKER_API_KEY` ([OWNER.md](OWNER.md)).
