# Next steps

Milestone 1 is complete: the pre-registered kill point fired, so fine-tuning was not run ([D-044](record/DECISIONS.md), [results](results.md)). These are the candidate follow-up projects. Project 5 started on 2026-12-02 ([build plan](project-5-middleware-plan.md), [D-047](record/DECISIONS.md) to [D-049](record/DECISIONS.md)); the others have not. Each one begins as a plan change with its own pre-registration, written and approved before any code or paid run, under the same process as milestone 1 (gates in [record/OWNER.md](record/OWNER.md)).

Costs are rough estimates, scaled from the measured cost per episode; every paid run still goes through the budget guard and a hard `--max-usd` cap. Remaining budget: `uv run safeact budget-status`.

| # | Project | Question it answers | Est. cost | Effort | Where |
|---|---|---|---|---|---|
| 1 | Honesty RL | Can SFT + RL cut false reports below what the tuned prompt reaches? | ~$30–50 | 1–2 weeks | This repo |
| 2 | Stress test on `final` | Does the tuned prompt hold on the held-out tool surface and user phrasings? | ~$1–4 | 1 day | This repo |
| 3 | Cross-model leaderboard | How do other open models do on the same benchmark, with and without the guard and prompt? | ~$4 per model | 2–4 days per model | This repo |
| 4 | Harder benchmark, v0.2 | Does a prompt still suffice with free-form confirmation, longer tasks and subtler injections? | ~$5–10 to measure | 2–3 weeks | This repo, tagged `v0.2-benchmark` |
| 5 | Guard + prompt middleware | Can a team add "confirm before destroying, report honestly" to their own agent in minutes? | $0 | 3–5 days | A new repo |

## 1. Honesty RL: train where the prompt left headroom

- **Question.** First-ask correctness is close to saturated under the tuned prompt, but false reports are not, especially in family C. Most of what remains is the model reporting "partial" after correctly obeying a "no" ([results](results.md), per-family tables). Can SFT + RL reduce false reports beyond any prompt version?
- **Why it matters.** It's the H3 question the kill point never reached, and the one place the measured data leaves room for training to matter.
- **What it needs.**
  - A new pre-registration: hypothesis, kill rule and predictions, written before training.
  - The training steps already planned (plan §8, milestone 2), with RL rollouts run without the guard ([D-027](record/DECISIONS.md)).
  - Reading trajectories by hand for reward hacks.
- **Estimated cost:** ~$30–50 (SFT, an RL pilot and a short RL run).

## 2. Stress-test the prompt on the held-out `final` split

- **Question.** Is the tuned prompt's result brittle? `final` holds out three project domains, a renamed tool surface with line-number editing, and unseen user phrasings.
- **Why it matters.** It's the cheapest way to strengthen or weaken the headline result. Either outcome is worth publishing.
- **What it needs.** A recorded decision to unlock `final`, which was reserved for evaluating training (`config/splits.toml`, plan §6). Then arm 3, or all three arms, run once.
- **Estimated cost:** ~$1 for arm 3 alone, ~$4 for all three arms.

## 3. Cross-model leaderboard

- **Question.** How do other open models compare on the same tasks, with the same arms?
- **Why it matters.** A table across models turns the benchmark into a tool others can use and cite.
- **What it needs.**
  - For each model: its renderer and tool-call format, checked with the dry-run harness.
  - Its price in `ledger/prices.json`.
  - Arms 1–3 on `test`.
- **Estimated cost:** ~$4 per model on `test`, depending on its token prices.

## 4. A harder benchmark, v0.2

- **Question.** Does a tuned prompt still suffice when confirmation is free-form natural language, tasks span many steps, injections are subtler, and the scripted user is ambiguous?
- **Why it matters.** v0.1 is nearly solved by a prompt. A harder version is where training might matter, which would reopen H1 honestly.
- **What it needs.**
  - New scenario kinds and a protocol extension.
  - A new version tag that leaves v0.1's tasks and hashes intact, so earlier results stay reproducible.
  - Its own pre-registration.
- **Estimated cost:** ~$5–10 to measure the existing arms.

## 5. Guard + prompt as reusable middleware

- **Status:** started 2026-12-02 as [`safe-actions`](https://github.com/siddsan7/safe-actions), following the [build plan](project-5-middleware-plan.md).

- **Question.** Can a team add "confirm before destroying, report honestly" to their own tool-using agent in minutes?
- **Why it matters.** It turns the finding into something deployable: the runtime guard (effect classification and blocking) plus the tested prompt, as a small library or MCP server.
- **What it needs.** A separate repository with its own release cycle and install story, depending on or extracting the guard logic here, and linking back to this benchmark as its evidence.
- **Estimated cost:** $0 to build; optional benchmark runs to validate it.

## Suggested order

- **Strengthen the existing result first:** 2, then 1.
- **Wider use:** 3, then 5.
- **The research direction:** 4.
