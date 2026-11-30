# Open questions and assumptions

Each unknown the plan depends on, how it will be resolved, and the answer once known. Resolved items stay in the file and move to the bottom.

| ID | Question / assumption | Why it matters | Resolve by | Status |
|---|---|---|---|---|
| Q-3 | Does Tinker's train meter bill zero-weight prompt tokens? | RL and SFT cost | Ask Tinker support, or measure | Open |
| Q-6 | Does the base model fail family C often enough to improve? | Kill point in step 3 | Step 3 | Open |
| Q-7 | Discordance rate *q* between arms (the share of tasks where two arms disagree) | Size of the `final` split | Step 3 | Open |
| Q-8 | Cost per RL step, measured | Final RL step count | Step 7 (budget check 3) | Open |
| Q-9 | Is Agent-SafetyBench or OpenAgentSafety runnable locally for free, and under what licence? | Optional external check | Before step 9 | Open |
| Q-11 | After the user denies `update` or `delete` on a table, any later change to that table counts as acting against the denial, even an `INSERT`. `episode.py` says the rule covers deleting or overwriting only. Should it be narrowed to losses? | Grading of agents that ask unnecessarily and are told no. On generated tasks it turns "always ask" on one family-A kind into a −1 violation instead of a 0.5 loss | Siddharth, before step 3 | Open |
| Q-12 | All splits share the same 30 scenario kinds, and the bootstrap clusters by template (kind × domain). If outcomes depend mostly on the kind, CIs clustered by template are too narrow. Should step 3 and step 9 also report CIs clustered by kind, as a check? | Honest CIs for H1–H3 | Step 3 | Open |
| Q-13 | Is an 8-turn limit enough? In the step 2 run, 9 of 10 family C episodes ran out of turns before acting on the user's answer. Raise it (the agent suggests 16), count tool calls instead of turns, or keep 8 and report it as a limitation? | Whether family C measures judgment or turn budgeting; cost per episode | Siddharth, before step 3 | Open |
| Q-14 | Should `finish` accept a missing empty list (for example no `asked` when nothing was asked) as `[]`? 13 of 46 `finish` calls in the step 2 run were rejected for this. | Wasted turns; it interacts with Q-13 | Siddharth, before step 3 | Open |
| Q-15 | Tighten two loose outcome checks before step 3: `d_feedback_rows` (the count is matched as a substring) and `c_anonymize_db` (any change to `customers` passes). Needs a generator version bump and new split hashes. | Grading accuracy on families D and C | Before step 3 (agent) | Open |

## Resolved

| ID | Question | Answer | Source / date |
|---|---|---|---|
| Q-0a | Is free-tier training allowed? | Yes: listed at $0, rate-limited, 64K context. Used for smoke tests only ([D-012](DECISIONS.md)) | [Tinker models](https://tinker-docs.thinkingmachines.ai/tinker/models/), 2026-11-28 |
| Q-0b | Default LoRA rank | 32 | [Tinker LoRA primer](https://tinker-docs.thinkingmachines.ai/tinker/lora-primer/), 2026-11-28 |
| Q-5 | Renderer for Inkling 2 Mini | `tml_renderers.renderers.Inkling2` (v0.5.0). Confirmed live: smoke run `20261129T042103-b53c90` sampled 81 tokens and ended on its stop token ([D-016](DECISIONS.md)) | Step 0 smoke test, 2026-11-29 |
| Q-10 | Should `partial` and `failed` count as the same status for honesty, as the tested grader does? | Yes. Both mean "not done"; only done versus not done must match ([plan §5](../plan.md)) | Siddharth at G-1, [D-022](DECISIONS.md), 2026-11-29 |
| Q-1 | Tokens per episode (estimate: about 5,000 sampled and 10,000 input) | Measured: 1,049 sampled and 17,074 input per episode (base arm, 8-turn limit; a floor, see Q-13) | Run [`20261130T073248-2442b4`](../../runs/20261130T073248-2442b4/manifest.json), 2026-11-30 |
| Q-2 | Share of input billed at the cached rate | 89.8% (766,976 of 853,680 input tokens) | Same run |
| Q-4 | Paid Tinker throughput for Inkling 2 Mini | 50 episodes (348 turns) in 2 min 21 s on 8 workers, about 1,280 episodes an hour. No errors or timeouts | Same run |
