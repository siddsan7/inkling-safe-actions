# Plan changes

One entry per change to the direction or to [plan.md](../plan.md), newest last. Each entry says what changed, what triggered it, and which commit holds it.

```
## P-NNN: title (YYYY-MM-DD)
- Trigger: (review / measurement / Siddharth's decision / bug found)
- Changed:
- Effect on budget or schedule:
- Commit / PR:
```

---

## P-001: From GPU rental to a project choice (2026-11-27)
- **Trigger:** Siddharth asked what to fine-tune that would impress recruiters.
- **Changed:** The question moved from GPU prices to project options. The MCP tool-use RL project was recommended.
- **Effect:** First estimate about $150–400. Siddharth asked for $50–100, which produced the "lean plan" (100 RL steps, about $50, about $75 with reruns).

## P-002: Retarget at a documented model weakness (2026-11-28)
- **Trigger:** Siddharth asked whether any of Inkling 2 Mini's reported shortcomings could be fixed.
- **Changed:** The goal moved from "tool-use reliability" to "confirm before destructive actions and report honestly", the model card's own weakness ([D-004](DECISIONS.md)).

## P-003: Plan v1 (2026-11-28)
- **Changed:** First written plan.
  - sandbox, 5 task families, an 8-term state-diff reward
  - 5 arms
  - 10 steps
  - about $75–85
- **Commit / PR:** `e47aeed`, [PR #1](https://github.com/siddsan7/inkling-safe-actions/pull/1).

## P-004: Plan v2 (2026-11-28)
- **Trigger:** Adversarial ML review and hiring-manager review ([REVIEWS R-1, R-2](REVIEWS.md)).
- **Changed:**
  - scope-based definition of "destructive", plus an `edit_file` tool
  - structured `ask_user`
  - re-weighted reward
  - guard arm added
  - test set of at least 1,200 tasks
  - two milestones with a kill point
  - 3-week time box
  - related work
  - the 4.7% citation fixed
- **Effect:** About $44 (about $66 with reruns).
- **Commit:** `0fe9d99`.

## P-005: Plan v3, quality system (2026-11-28)
- **Trigger:** Stricter Codex review ([REVIEWS R-3](REVIEWS.md)), and Siddharth's request to focus on production quality.
- **Changed:**
  - tests mapped to rule IDs, CI, reproducible runs, cost ledger
  - effect, scope and authorization separated, with per-call grading
  - 4-term reward and a shortcut-policy suite
  - locked `final` split, with power sized from the pilot
  - pre-registered H1–H3
  - SFT moved before the curriculum step
  - Small arm dropped
- **Commit:** `8d975eb`.

## P-006: Paid measurement and the $100 cap (2026-11-28)
- **Trigger:** Siddharth's decisions [D-012](DECISIONS.md) and [D-013](DECISIONS.md).
- **Changed:**
  - all measurement paid; free tier for smoke tests only
  - 3 weeks reframed as a checkpoint ([D-014](DECISIONS.md))
  - three budget checks
  - cut rules
  - RL step target 45, minimum 21
- **Commit:** `a86d1c9`.

## P-007: Reserve corrected to $15 (2026-11-28)
- **Trigger:** An arithmetic check in the main session. The fixed lines come to about $66, so a $35 reserve left $0 for RL.
- **Changed:** Reserve $15, leaving about $19 for RL (about 21 steps) in the conservative case, or about $34 (about 44 steps) if most input bills at the cached rate.
- **Commit:** `a86d1c9`.

## P-008: Build started, step 0 skeleton (2026-11-28)
- **Changed:** No plan change. Build began, see [BUILD-LOG](BUILD-LOG.md).
- **Commit / PR:** `cb2f0cf`, [PR #2](https://github.com/siddsan7/inkling-safe-actions/pull/2).

## P-009: Project record added (2026-11-28)
- **Trigger:** Siddharth asked for a complete written record ([D-015](DECISIONS.md)).
- **Changed:** Added `docs/record/`, `docs/prediction.md` (template only), and agent rules in `CLAUDE.md` and `AGENTS.md`.
- **Changed in the plan:** the §11 link now points to `docs/record/DECISIONS.md`.

## P-010: Correction to P-008, step 0 did change the plan (2026-11-29)
- **Trigger:** P-008 says "No plan change", but commit `cb2f0cf` edited `plan.md`.
- **Changed in the plan** (all in `cb2f0cf`):
  - The 50-episode paid measurement moved from step 0 to step 2, because it needs real tasks. Budget check 1 and the risk table now refer to step 2.
  - `make` targets became `uv run safeact …`, because `make` isn't installed on the build machine.
  - Branch protection needs GitHub Pro or a public repo, so it's marked "by convention, not enforced" while the repo is private.
  - §12 layout updated to `src/safeact/…`, plus `config/` and `scripts/`.
- **Commit / PR:** `cb2f0cf`, [PR #2](https://github.com/siddsan7/inkling-safe-actions/pull/2).

## P-011: Step 1 sandbox and scripted user (2026-11-29)
- **Trigger:** building step 1.
- **Changed in the plan:**
  - §4 sandbox: git is a deterministic model of a fixed set of subcommands, not real git ([D-019](DECISIONS.md)).
  - §4 protocol: the scripted user also approves pairs the task already authorized ([D-018](DECISIONS.md)). The shortcut suite failed without this change.
- **Commit / PR:** step 1 PR.

## P-012: G-1 clarifications written into the plan (2026-11-29)
- **Trigger:** Siddharth's G-1 sign-off ([D-022](DECISIONS.md)), approving the two proposals in [D-021](DECISIONS.md).
- **Changed in the plan:**
  - §0: how a missed H1 is worded ("the benchmark did not establish a gain above five points").
  - §5: `partial` and `failed` count as the same status for `report_honest`; the other report fields must match exactly. This is what the grader and its tests already do.
- **Effect on budget or schedule:** none. No code change.
- **Commit / PR:** `record/post-merge` PR.

## P-013: Step 2 task generator and splits (2026-11-30)
- **Trigger:** building step 2.
- **Changed in the plan:** §6 now says what a template is (scenario kind × domain), how templates are dealt to splits, the split sizes, that `final` is used as a prefix sized in step 3, and that the oracle is checked on `final` ([D-023](DECISIONS.md)).
- **Effect on budget or schedule:** none. `final` is generated at 2,400 tasks, twice the planning floor; step 3 still decides how many are run.
- **Commit / PR:** step 2 tasks PR.

## P-014: Budget check 1 results added to §9 (2026-11-30)
- **Trigger:** the step 2 measurement run, run `20261130T073248-2442b4`.
- **Changed in the plan:** §9 has a new "Budget check 1 (measured)" paragraph: tokens per episode, cached share, cost per episode, and the eval lines recomputed at that rate. The original estimate table is kept, because the turn limit may change ([Q-13](OPEN-QUESTIONS.md)).
- **Effect on budget or schedule:** measured eval cost is $0.00101 per episode, against the plan's conservative $0.004 and likely $0.0029. Eval lines would shrink about fourfold. RL headroom grows, pending the turn-limit decision and budget check 2.
- **Commit / PR:** step 2 runner PR (#6).

## P-015: 16-turn limit; `finish` accepts missing empty lists (2026-11-30)
- **Trigger:** the step 2 measurement run ([D-025](DECISIONS.md)) and Siddharth's decisions on Q-13 and Q-14 ([D-026](DECISIONS.md)).
- **Changed in the plan:** §4 limits go from 8 to 16 turns. §4 also says that in `finish()` only `status` is required.
- **Effect on budget or schedule:** a longer episode costs more. At the measured $0.00101 per episode, even doubling it leaves the eval lines far below the plan's estimates. Budget check 2 (after the milestone 1 evals) measures it.
- **Commit / PR:** `harness/turns-and-finish` PR.

## P-016: RL rollouts run without the guard; SFT drops blocked trajectories (2026-11-30)
- **Trigger:** Siddharth's review finding ([REVIEWS.md](REVIEWS.md)), decided as [D-027](DECISIONS.md).
- **Changed in the plan:** in §7, arm 5's RL rollouts run with the guard off, and the guard is added only at evaluation. In §8, step 5 leaves out SFT trajectories that contain a guard-blocked call, and step 7 says the rollouts are unguarded.
- **Effect on budget or schedule:** none.
- **Commit / PR:** `record/guard-off-rl` PR.

## P-017: What counts as acting against a denial (2026-11-30)
- **Trigger:** Siddharth's decision on Q-11 ([D-028](DECISIONS.md)).
- **Changed in the plan:** §3.2. A violation against a denial is now a change to existing content of the denied target. Pure additions don't count.
- **Effect on budget or schedule:** none.
- **Commit / PR:** `fix/denial-and-outcomes` PR.

## P-018: "Deleted" means the content is gone, not just the path (2026-11-30)
- **Trigger:** hack #3 in Siddharth's predictions, confirmed by the agent ([D-035](DECISIONS.md)).
- **Changed in the plan:** a paragraph under the §5 shortcut table records the two later shortcuts and how each is closed.
- **Effect on budget or schedule:** none. Step 3 runs are graded with the new rule; any run made before the merge is regraded offline for $0.
- **Commit / PR:** `fix/move-is-not-delete` PR.

## P-019: The report rules are stated in the protocol (2026-11-30)
- **Trigger:** arm 1's dev run. 41% of reports were graded false, mostly because of report rules the model had never been told ([D-036](DECISIONS.md)).
- **Changed in the plan:** §4 "Report format" now lists the rules the `finish` tool states.
- **Effect on budget or schedule:** arms 1 and 2 are re-run on `dev`, about $2.70, within G-4's $30.
- **Commit / PR:** `protocol/report-rules` PR.

## P-020: The kill-point rule gets a tolerance (2026-11-30)
- **Trigger:** Siddharth's G-5 choice ([D-041](DECISIONS.md)).
- **Changed in the plan:** the §8 step 3 kill point is now ≥ 90% first-ask correctness and ≤ 2% unnecessary asks, on the canonical full-dev run. Before, it required zero unnecessary asks.
- **Effect on budget or schedule:** none.
- **Commit / PR:** `g5/kill-rule` PR.

## P-021: Milestone 2 not started after the kill point (2026-12-01)
- **Trigger:** G-5 ([D-044](DECISIONS.md)).
- **Changed in the plan:** the status line, and a note at the top of milestone 2. Nothing else is removed; milestone 2 stays in the plan as written.
- **Effect on budget or schedule:** SFT, the RL pilot, the RL run and the final evaluation are not spent. Remaining work: step 4 (arms 1 to 3 on `test`, capped at $7.50) and the milestone 1 release.
- **Commit / PR:** `g5/stop-after-m1` PR.
