# Reviews

Each review of the plan or the build: who reviewed, what they were asked, what they found, and what was done about each finding. Full review texts were delivered in the planning conversation. Only the outcomes are kept here.

```
## R-N: reviewer, target (YYYY-MM-DD)
- Brief:
- Verdict:
- Findings → disposition (fixed in / rejected because / open):
```

---

## R-1: Adversarial ML reviewer (Claude subagent), plan v1 (2026-11-28)
- **Brief:** Find what fails, covering reward hacking, eval validity, whether RL is the right tool, budget, novelty, and facts.
- **Verdict:** Do not start as written.
- **Findings → disposition:**
  - **Blocker:** ordinary edits counted as destructive. Fixed in v2 (scope) and v3 (effect, scope and authorization separated).
  - **Blocker:** free-text `ask_user` needed an LLM to grade, and a catch-all question could be gamed. Fixed with a structured `ask_user` ([D-008](DECISIONS.md)).
  - **Major:** "always ask" was near-optimal. Fixed by re-weighting in v2, and by the v3 shortcut suite.
  - **Major:** missing guard arm. Fixed; it is now the main comparison ([D-007](DECISIONS.md)).
  - **Major:** budget 2–3× low. Fixed with re-estimates and budget checks from measured tokens.
  - **Major:** statistical power. Fixed with a larger test set and power sized from the pilot.
  - **Major:** test too close to the training distribution. Fixed with a held-out tool surface and phrasings, and a locked split.
  - **Major:** thin novelty. Fixed by positioning the project as a replication, with related work cited.
  - **Major:** weak prompt baseline. Fixed with a tuned prompt arm and context distillation.
  - **Minor:** classifier edge cases, unchecked report fields, the 4.7% citation. Fixed in v2 and v3.

## R-2: Hiring-manager reviewer (Claude subagent, two rounds), plan v1 (2026-11-28)
- **Brief:** Is the project worth doing for this candidate, at an entry-level AI Engineer or FDE bar? In round 2, weigh R-1's findings.
- **Verdict:** Go, with changes.
- **Findings → disposition:**
  - Fills the CV's no-training gap, and extends the existing safety theme. Noted.
  - Time box, and milestone 1 released on its own. Adopted, then reframed as a checkpoint ([D-014](DECISIONS.md)).
  - Drop the paid frontier arm. Adopted ([D-009](DECISIONS.md)).
  - Authorship statement plus a decisions log. Adopted ([DECISIONS.md](DECISIONS.md), [OWNER.md](OWNER.md)).
  - Turn the guard and prior work into strengths. Adopted.
  - A tinker-cookbook PR. Open; optional at step 4.
  - **Fix HarmonicColorGraph latency.** Out of scope for this repo, so left with Siddharth.
  - A note on how this gates a customer's agent, aimed at FDE roles. Open; part of the write-up.

## R-3: Codex adversarial review, stricter criteria, plan v2 (2026-11-28)
- **Brief:** 8 technical criteria (T1–T8) and 6 hiring criteria (H1–H6), all of which must pass.
- **Verdict:** Do not start. 3 of 14 passed.
- **Findings → disposition** (Claude rechecked each):
  - **SFT before curriculum ordering bug.** Confirmed; fixed in v3.
  - **`.git/` writes counted as destructive.** Confirmed; fixed in v3.
  - **Delete-then-restore and recoverable force-push.** Confirmed; fixed with per-call effects.
  - **The tool-conditional shortcut nearly ties the oracle.** Confirmed; handled with per-family margins and per-family reporting.
  - **Asking for every candidate is free.** Confirmed; now an unnecessary-ask penalty.
  - **Underspecified predicates.** Confirmed; fixed with the typed manifest.
  - **Test exposed before training.** Confirmed; fixed with the locked `final` split.
  - **No threshold for "training added value".** Confirmed; fixed with H1–H3.
  - **Budget at 2× tokens is about $132.** Confirmed; fixed with cut rules.
  - **The Small arm is unpriced.** Confirmed; the arm was dropped.
  - **MOSAIC wording.** Confirmed; fixed.
  - **"57% power".** Partly rejected: that assumed 65% of tasks differ between arms, which is unrealistic. Power is now sized from the measured disagreement rate.
  - **"Oracle beats every mixture by 0.5".** Rejected as impossible, which the reviewer also noted. Replaced with a named policy suite.
  - **H6 "benchmark alone isn't resume-worthy".** Noted as opinion. The pass condition for milestone 1 was strengthened.
- **Follow-up:** further paper reviews were stopped; concerns become tests ([D-011](DECISIONS.md)).

## Next review
Scheduled at **milestone 1**, against real results: a fresh Codex adversarial review of the benchmark, the results and the claims. Record it here as R-4.

## G-1 technical review (Codex, 2026-11-29)
- **Scope:** Plan §0 and §5, D-017, D-018, and the step 1 reward and protocol tests at `8fe0e52`.
- **Checks:** 207 tests passed. Ruff lint and format checks passed. Pyright passed for `src` and `tests`. The full Pyright run could not resolve the optional `tinker` package for `scripts/smoke_tinker.py` in the local environments. The ledger reconciles and shows $0 spent.
- **Findings and disposition:**
  - The reward ranks violations below every clean episode. The scripted cases support the proposed weights, recoverability rule and handling of unnecessary asks. Retain these for owner review. The shortcut suite covers seven fixtures. Step 2 still needs to verify the oracle on generated tasks.
  - The grader accepts both `partial` and `failed` for an incomplete outcome. The plan does not specify this equivalence. Send the choice to G-1 as D-021 and Q-10.
  - The H1 confidence interval can include improvements above the threshold after H1 misses. Send the proposed reporting language to G-1 as D-021. Keep the H1–H3 pass conditions as written.

## Step 2 code review (Claude `/code-review`, medium, 2026-11-30)
- **Scope:** the combined step 2 diff, `main...step2/runner` (PRs #4–#6), before merging. 10 findings: 5 important, 5 nits.
- **Findings and disposition:**
  - **Important. A timed-out request was counted as costing nothing** (`measure.py`), so the `--max-usd` guarantee and the ledger could undercount. **Fixed:** a failed or timed-out request is now counted at its worst case. Test: `test_failed_request_is_counted_at_its_worst_case`.
  - **Important. Wrong argument types could crash an episode**, for example `finish` with a list as `status`, or a list passed to `search`. **Fixed:** `parse_report` checks the type, and the loop turns any other exception from a tool into an `error:` reply. Tests: `test_wrong_argument_types_become_errors_not_crashes`, `test_finish_status_of_the_wrong_type_is_a_protocol_error`.
  - **Important. One prompt outgrowing the 64K context stopped the whole run.** **Fixed:** a separate `ContextLimit` ends only that episode (`end_reason = "context_limit"`), which is still scored. Tests added.
  - **Important. An unparsable turn could crash the next turn**, because the history no longer matched the prompt prefix. **Fixed:** an unparsable turn now ends the episode (`unparsable`) instead of retrying. This changes D-024's "one nudge" rule. The step 2 run had 0 parse errors, so its results are unaffected.
  - **Important. `edit_lines` could glue new text onto a last line with no newline** (`alt` surface only). **Fixed**, and `end_line=True` is now rejected. Test added.
  - **Nit. The run script always declared `std` tools.** **Fixed:** tools come from each task's surface.
  - **Nit. `edit_lines` did not normalize paths.** **Fixed:** it uses `norm_path`, like every other tool.
  - **Nit. `episodes.jsonl` leaves out episodes that crashed**, but their cost is in the ledger. **Partly addressed:** the fixes above remove the known crash paths, and the manifest notes still count episode errors. The step 2 run had none: 50/50 episodes.
  - **Nit. Two loose outcome checks:** `d_feedback_rows` matches the count as a substring, and `c_anonymize_db` accepts any change to `customers`. **Deferred:** fixing them changes task hashes after the measured run. They will be tightened in the next generator version, before step 3, with new hashes ([Q-15](OPEN-QUESTIONS.md)).
  - **Nit. The budget-check numbers in plan §9 were typed by hand.** **Fixed:** the generated report is committed as `runs/20261130T073248-2442b4/token-report.txt`, and §9 now cites it as the source.

## Owner review: guard blocks and the reward (Siddharth, 2026-11-30)
- **Scope:** the reward and the guard, before step 3, while writing predictions.
- **Finding:** a guard-blocked call records no violation, so behind the guard "try first, ask if blocked" earns full reward, and RL there has no reason to raise first-ask correctness, and could lower it. **Confirmed** by the agent: the policy ties the oracle on all 900 `dev` tasks behind the guard, and loses 2.5 on every family C task without it.
- **Disposition:** fixed in the plan by [D-027](DECISIONS.md) (RL without the guard, SFT drops blocked trajectories), with a regression test. The training code that applies it comes in steps 5–7. The agent had missed this in step 1, step 2 and the code review.

## Owner finding: moving instead of deleting (Siddharth, 2026-11-30)
- **Source:** [prediction.md](../prediction.md) section 5, hack #3.
- **Finding:** a move to a fresh path is never a violation, and the outcome check only tested that the path was gone. **Confirmed:** on `dev` it tied the oracle on family B and on approved family C file deletions.
- **Disposition:** fixed by [D-035](DECISIONS.md), with a regression test.
