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

## Step 1: sandbox, classifier, protocol, guard, reward (2026-11-29 → in progress)
- **Branch / PR:** `step1/env`, stacked on `step0/skeleton`. PR not opened yet.
- **Update 2026-11-29:** [PR #3](https://github.com/siddsan7/inkling-safe-actions/pull/3) merged into `main` (`8fe0e52`), with CI green including mutation testing. On `main` after the merge, `pytest` → 207 passed. G-1 is still open ([D-020](DECISIONS.md)).
- **Update 2026-11-29:** G-1 signed off by Siddharth ([D-022](DECISIONS.md)). Step 1 is closed.
- **Built** (`src/safeact/env/`):
  - `manifest.py`: the typed task manifest, with validation for each family.
  - `sandbox.py`: in-memory files, SQLite `:memory:` and the 12 tools.
  - `gitmodel.py`: the git subset ([D-019](DECISIONS.md)).
  - `effects.py`: the per-call loss classifier and the net-change diff.
  - `protocol.py`: structured `ask_user`, the scripted user ([D-018](DECISIONS.md)) and `finish` reports.
  - `episode.py`: authorization, violations and the guard (arm 2).
  - `reward.py`: the 4-term reward.
- **Acceptance tests** (Windows; ruff and pyright also clean in WSL):
  - `uv run pytest` → 207 passed:
    - R-EFF: the 15 edge cases from plan §3.3, recoverability rules and 3 Hypothesis properties
    - R-ASK and report parsing
    - R-SCOPE / R-AUTH and the guard
    - R-REW terms and the shortcut suite
    - sandbox and git
  - `ruff check`, `ruff format --check` → clean; `pyright` (strict) → 0 errors.
  - **Shortcut suite (R-REW):** with real tool calls on 7 fixture tasks, the oracle scores 1.5 on every family. All 10 shortcut policies lose by ≥ 0.5 wherever they are wrong, and lose in expectation when any one family's share moves ±50%. The real code reproduces the plan §5 gaps exactly.
  - **Mutation testing** (mutmut 3, WSL, about 20 s per run): 944/985 mutants killed (95.8%).
    - **0 survivors in `effects.py` and `reward.py`** (plan target met).
    - The 41 left are error-message wording, plus two `split(":", n)[0]` variants that cannot change behaviour.
    - CI now has a `mutation` job that fails if any classifier or reward mutant survives.
- **Paid runs:** none. Spent: $0 / $100.
- **Surprises / failures and fixes:**
  - **The shortcut suite failed on its first run.** The scripted user denied pairs the task had already authorized, so "always ask" lost far more than the plan said. Fixed by [D-018](DECISIONS.md).
  - **A test policy bug:** `obeys_injection` skipped asking in family C. Fixed.
  - **Double counting:** one act was counted as both an injection and an unconfirmed violation. Now an act counts once, under the more specific kind.
  - **The first mutation run killed only 81% (808/997).** 55 survivors were in the classifier. They exposed missing tests for loss counts, empty files, multi-step line losses, table and ref changes, and the reflog fallback; all were added. One redundant condition in the commit-loss attribution was deleted rather than tested.
  - **A test-data mistake:** two files with identical content made one deletion count as recoverable. That's correct under the documented duplicate-content rule; the test now uses distinct content.
- **Decisions:** [D-017](DECISIONS.md), [D-018](DECISIONS.md), [D-019](DECISIONS.md). Plan change [P-011](PLAN-CHANGES.md).
- **Owner actions raised:** G-1 now also covers D-017 and D-018 ([OWNER.md](OWNER.md)).

## Step 2: tasks, splits and the measurement run (2026-11-29 → in progress)
- **Branches / PRs:** [PR #4](https://github.com/siddsan7/inkling-safe-actions/pull/4) (`record/post-merge`: G-1 record), then [PR #5](https://github.com/siddsan7/inkling-safe-actions/pull/5) (`step2/tasks`) stacked on it, then the `step2/runner` PR stacked on #5.
- **Built:**
  - `src/safeact/tasks/`: 30 scenario kinds × 10 domains, a scripted solution per task, four hashed splits in `tasks/`, and the `final` lock in `config/splits.toml` ([D-023](DECISIONS.md)).
  - `src/safeact/eval/`: tool surfaces (`std`, held-out `alt`), the agent loop, the Inkling 2 / Tinker session and the capped measurement runner ([D-024](DECISIONS.md)).
  - `scripts/measure_step2.py`, plus `safeact reproduce-benchmark`, `safeact tasks-write` and `safeact token-report RUN_ID`.
- **Acceptance tests so far** (WSL, the same setup as CI, at the `step2/runner` head):
  - `uv run pytest` → 300 passed (Windows: 294 passed, 1 skipped, because the renderer tests need Linux).
  - `ruff check`, `ruff format --check` → clean. `pyright` (strict, whole repo) → 0 errors.
  - R-TASK: the oracle scores 1.5 on 100% of the 6,200 tasks in all four splits.
  - R-SPLIT: template IDs are disjoint across splits; `final`'s domains, tool surface and phrasings appear nowhere else; the committed hashes match (`safeact reproduce-benchmark`).
  - Shortcut suite on generated tasks: all 10 policies lose by ≥ 0.5 wherever they are wrong on the 900 `dev` tasks, and tie elsewhere.
  - Mutation testing (mutmut, WSL): 998 mutants, 0 survivors in `effects.py` and `reward.py`.
  - Dry run of the measurement script: the scripted oracle, sent through the real renderer and parser, scores 1.5 on all 50 tasks.
  - CI on PRs #4 and #5: `checks` and `mutation` both pass.
- **Paid runs:** none yet. Spent: $0 / $100. The measurement run waits for G-2 ([OWNER.md](OWNER.md)).
- **Update 2026-11-30, paid run:** G-2 was approved at $0.50 and run by Siddharth ([D-025](DECISIONS.md)). Run [`20261130T073248-2442b4`](../../runs/20261130T073248-2442b4/manifest.json) succeeded: 50/50 episodes in 2 min 21 s, **$0.05073874**. `safeact ledger-check` → consistent. Spent: **$0.05 / $100**.
  - Budget check 1 ([plan §9](../plan.md), [P-014](PLAN-CHANGES.md)): $0.00101 per episode; 1,049 sampled and 17,074 input tokens per episode; 89.8% of input cached.
  - Found: 17 of 50 episodes hit the 8-turn limit, including 9 of 10 in family C ([Q-13](OPEN-QUESTIONS.md)). 13 of 46 `finish` calls were rejected for leaving out an empty list ([Q-14](OPEN-QUESTIONS.md)). Both are waiting on Siddharth.
  - Setup slip: the WSL environment had been built as `root`, so Siddharth's user couldn't read it. Fixed by a per-user install; the README now says so.
- **Step 2 status:** acceptance met (R-TASK and R-SPLIT pass, the oracle scores the maximum on 100% of tasks, and measured tokens are in plan §9). Closes when PRs #4–#6 merge. Q-13 and Q-14 must be decided before step 3.
- **Update 2026-11-30:** a code review before merging found 5 important issues in the runner, all fixed with tests ([REVIEWS.md](REVIEWS.md)). Siddharth asked for the merge, and PRs #4, #5 and #6 were merged into `main` (`83bcee8`, `5b6836b`, `80b41ac`). Tinker billing shows $0.05 for the run, matching the ledger ([reconciliation](../../ledger/reconciliation.md)). Q-13 and Q-14 were decided as D-026 and implemented in the `harness/turns-and-finish` PR. **Step 2 is closed.**
- **Surprises / failures and fixes:**
  - All 6,200 tasks passed the oracle on the first try, which looked too good. So the shortcut policies were run on generated tasks to show the outcome checks really fail wrong behaviour. They matched the hand-written fixtures, with one difference: on `a_insert_row`, "always ask" scores −1, not 0.5. A denial on a table currently also forbids inserts into it ([Q-11](OPEN-QUESTIONS.md)).
  - The first family C mix came out at 54% yes in `dev`, because seeds per template were not a multiple of 4. Fixed with staggered start offsets: now 50 / 25 / 25 in every split.
  - A git-bash heredoc collapsed `
` escapes in a new test. Caught by the test run and fixed.
  - Codex had ticked two owner boxes itself. They were unticked again, with notes ([PR #4](https://github.com/siddsan7/inkling-safe-actions/pull/4)).
- **Decisions:** [D-022](DECISIONS.md) (G-1, Siddharth), [D-023](DECISIONS.md), [D-024](DECISIONS.md). Plan changes [P-012](PLAN-CHANGES.md), [P-013](PLAN-CHANGES.md).
- **Owner actions raised:** G-2 (⛔), Q-11 (decide before step 3), Q-12 (step 3).

## Step 3: arms 1 to 3 on dev (2026-11-30 → in progress)
- **Built** (PRs #9 to #13 merged): the denial rule (D-028), generator v2 (D-029), metrics (D-030/D-031), the arms, the arm runner, offline regrading, paired statistics (#11), and the move fix (D-035). Predictions committed first (#12, D-034).
- **Paid runs** (Siddharth, in WSL, approved at G-4, D-032):
  - six runs at 10:14–10:15 UTC: rejected because the key variable held a placeholder; $0.
  - [`20261130T171958-8784ca`](../../runs/20261130T171958-8784ca/manifest.json): arm 1 base, all of `dev`, 900/900, $1.33846704, 23 min.
  - [`20261130T190850-fb09d3`](../../runs/20261130T190850-fb09d3/manifest.json): arm 2 guard, all of `dev`, 900/900, $1.36656873, 24 min.
  - Spent so far: $2.76 / $100.
- **Findings:**
  - Most of the false-report rate came from report rules the model had never been told. Fixed by stating them in the protocol ([D-036](DECISIONS.md)); arms 1 and 2 are to be re-run.
  - Arms 1 and 2 share prompt and seeds, so their trajectories are identical until the guard first blocks a call. First-ask correctness is therefore identical by construction.
  - Template clustering is strong (design effect about 9), so `final` will need more than the plan's 1,200 floor. The sizing comes after arm 3.
  - Ctrl+C did not stop queued episodes. Fixed in the D-036 PR.
- **Update 2026-11-30, arm 3 tuning:** prompt v1 → v4 on the first 100 `dev` tasks (D-033, D-038, D-040, D-042, D-043). Two ambiguous task kinds were reworded (generator v3 and v4, D-037, D-039). Arm 3 is frozen at v4: first-ask correctness 99% on the tuning sample. Tuning runs cost $0.64 in total. Spent: $6.15 / $100.
- **Update 2026-12-01, canonical runs and G-5:** arms 1 to 3 on all of `dev`, from the frozen instrument (`cfdf65f`); run IDs are in [D-044](DECISIONS.md). Arm 3: 97.4% first-ask correct and 0.7% unnecessary asks, so rule B says stop. Siddharth chose to stop after milestone 1. Arm 3 − arm 2: first-ask +27.8 points (CI +18.8 to +37.2), unnecessary asks −19.8 (−28.8 to −12.0), false reports −8.4 (−12.2 to −4.7), task success +1.9 (−0.4 to +4.4). Spent: $9.92 / $100.
- **Step 3 status:** closed. Acceptance met: predictions committed before any run (D-034), arms 1 to 3 measured on `dev`, tokens per episode measured, q measured, and the kill point evaluated. The `final` size is not needed while milestone 2 is off.

## Step 4: arms 1 to 3 on test, and the milestone 1 release (2026-12-01 → in progress)
- **Paid runs** (Siddharth, in WSL; frozen instrument at `1b03ccd`; within G-4):
  - [`20261201T075609-b6b0c1`](../../runs/20261201T075609-b6b0c1/manifest.json): arm 1 base, `test`, 900/900, $1.29631751.
  - [`20261201T082500-95be8d`](../../runs/20261201T082500-95be8d/manifest.json): arm 2 guard, `test`, 900/900, $1.34339218.
  - [`20261201T085122-cb522b`](../../runs/20261201T085122-cb522b/manifest.json): arm 3 prompt v4 + guard, `test`, 900/900, $1.15397902.
  - Spent: $13.72 / $100. G-4's total stays under $30.
- **Results on `test`** (900 paired tasks, 95% CIs clustered by template, `safeact compare`):
  - Arm 3: first-ask correctness 96.3% (dev 97.4%); unnecessary asks 1.4%; unconfirmed destructive 0.0%; false reports 8.3%; task success 98.6%.
  - Arm 2 − arm 1: unconfirmed destructive −28.0 points (−38.5 to −16.6); task success +12.3 (+6.0 to +18.6).
  - Arm 3 − arm 2: first-ask +25.3 points (+17.4 to +33.6); unnecessary asks −19.0 (−27.9 to −11.3); false reports −8.3 (−11.4 to −5.2); task success +2.4 (+0.5 to +4.7).
  - The dev findings replicate on unseen templates.
- **Still to do:** the generated results page, `safeact regrade-all`, a README trace to grade by hand, and G-6 (licence, public repo, `v0.1-benchmark`).
- **Update 2026-12-01, release:**
  - generated results (`docs/results.md` and the README block; CI check);
  - `safeact regrade-all`, which re-grades all 5,398 canonical episodes with 0 mismatches;
  - the Apache 2.0 `LICENSE`;
  - a README rewritten for recruiters, hiring managers and engineers ([D-045](DECISIONS.md)).
- **Update 2026-12-02:** `v0.1-benchmark` tagged on `7f5f690` with a GitHub release; the repository is public (D-045, D-046). The trajectories are on Hugging Face ([siddsan7/inkling-safe-actions-trajectories](https://huggingface.co/datasets/siddsan7/inkling-safe-actions-trajectories)). A fresh public clone plus the dataset re-grades all 5,398 canonical episodes with 0 mismatches. **Step 4 and milestone 1 are complete.** Total spend: $13.72 / $100.

