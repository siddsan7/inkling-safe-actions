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

## Step 0: skeleton (2026-11-28 → 2026-11-29)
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
- **Smoke test, attempt 1 (2026-11-29, by Siddharth with his key):** failed before any request was sent: `RuntimeError: Thinking Machines models do not support get_tokenizer`. Nothing was written to `runs/` or the ledger. Fix ([D-016](DECISIONS.md)):
  - the prompt is now built with `tml_renderers.renderers.Inkling2`
  - the script runs in WSL
  - a `--dry-run` flag checks rendering and the budget guard with no key

  WSL dry run: prompt 18 tokens, projected $0. Without a key it exits with code 2.
  - WSL checks: pyright → 0 errors; pytest → 47 passed; ruff clean.
  - Windows checks: the same results.
- **Smoke test, attempt 2 (2026-11-29, run by Siddharth in WSL):** **passed.** Run [`20261129T042103-b53c90`](../../runs/20261129T042103-b53c90/manifest.json):
  - free model, renderer `Inkling2`
  - 18 prefill tokens, 0 cached, 81 sampled; stop reason `stop`
  - cost $0
  - `safeact ledger-check` → consistent

  The manifest records `git_dirty: true`: the run used the renderer fix before it was committed. The fix is in the next commit, and later runs must be made from committed code.
  - **Display bug:** the reply printed as `<could not parse 81 tokens: AttributeError>`. The parse itself succeeded, but the display code called a method that parsed `chat.Message` objects don't have. Fixed and checked offline: rendering a known reply and parsing it back prints the text, and a cut-off stream reports `unterminated_content`. The ledger and manifest were not affected.
- **Step 0 status:** acceptance met (CI green; the smoke test produced a manifest and a $0 ledger row). Step closed on 2026-11-29.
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
