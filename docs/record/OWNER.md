# Owner guide: what Siddharth needs to do

This is the one file to check. Agents keep it current, and they must tell you in chat whenever something here needs you (see `CLAUDE.md` / `AGENTS.md`).

Legend: ⬜ not started · 🟡 in progress · ✅ done · ⛔ blocking the build right now

## Now


|     | Action                                                                                                                                                                                                                                                                                                                                                                                                                                                           | Why it needs you                                                                                                           | Blocks                      |
| --- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------- | --------------------------- |
| ✅   | Create a Tinker account and set `TINKER_API_KEY` in your own shell. Never paste it into chat or a file. *Agent note 2026-11-29: looks done (the step 0 smoke test ran with your key); tick it yourself.*                                                                                                                                                                                                                                                         | Agents may not create accounts or handle keys                                                                              | Step 0 smoke test           |
| ✅   | Review and merge PRs #1 (plan) and #2 (step 0) when ready. *Agent note 2026-11-29: looks done (both merged, [D-020](DECISIONS.md)); tick it yourself.*                                                                                                                                                                                                                                                                                                           | Only you merge                                                                                                             | Clean history on `main`     |
| ✅   | Read [plan §5](../plan.md) (reward) and [§0](../plan.md) (H1–H3). Say "approved" or what to change. *Agent note 2026-11-29: you approved in chat; recorded as [D-022](DECISIONS.md). Tick it when you are happy with the record.*                                                                                                                                                                                                                                | You must be able to defend these at a whiteboard                                                                           | Step 1 reward code          |
| ✅   | Write the G-1 sign-off in [DECISIONS.md](DECISIONS.md). Include your choices on report status and the H1 conclusion ([D-021](DECISIONS.md#d-021-proposed-clarifications-for-g-1-2026-11-29)). *Agent note 2026-11-29: your chat approval is quoted in [D-022](DECISIONS.md); add your own words there if you want, then tick.*                                                                                                                                   | G-1 stayed open after PR #3 merged ([D-020](DECISIONS.md#d-020-prs-13-merged-before-the-written-g-1-sign-off-2026-11-29)). | Start of step 2             |
| ✅   | Decide [Q-11](OPEN-QUESTIONS.md): should a denial on a table also forbid harmless inserts into it? The agent suggests narrowing the rule to losses, which matches what `episode.py` says it does. *Agent note 2026-11-30: you chose "changes to existing content" ([D-028](DECISIONS.md)). Tick it.*                                                                                                                                                             | It changes grading, which you signed off at G-1                                                                            | Step 3 (not G-2)            |
| ✅   | **G-2:** approve and run the step 2 measurement run (cap $0.50). *Agent note 2026-11-30: you approved and ran it. Run `20261130T073248-2442b4` succeeded, 50/50 episodes,$0.0507 ([D-025](DECISIONS.md)). Tick it when you're satisfied.\*                                                                                                                                                                                                                       | Paid run; only you hold the key                                                                                            | Budget check 1, then step 3 |
| ✅   | Check that the Tinker billing page shows about **$0.05** for 2026-11-30, and tell the agent the exact figure so it can be recorded in `ledger/reconciliation.md` (plan §2.4). *Agent note 2026-11-30: you confirmed $0.05; recorded in [ledger/reconciliation.md](../../ledger/reconciliation.md). Tick it.*                                                                                                                                                     | Agents can't see your billing page                                                                                         | Budget check 1 sign-off     |
| ✅   | Decide [Q-13](OPEN-QUESTIONS.md): raise the 8-turn limit? 9 of 10 family C episodes ran out of turns. The agent suggests 16 turns; the measured cost stays far under budget. This is a plan change (§4). *Agent note 2026-11-30: you chose 16 turns ([D-026](DECISIONS.md)). Tick it.*                                                                                                                                                                           | Without a fix, family C measures turn budgeting more than judgment                                                         | Step 3                      |
| ✅   | Decide [Q-14](OPEN-QUESTIONS.md): should `finish` accept a missing empty list as `[]`? 13 of 46 `finish` calls were rejected for leaving out an empty `asked` list. *Agent note 2026-11-30: you said yes ([D-026](DECISIONS.md)). Tick it.*                                                                                                                                                                                                                      | It changes the protocol you signed off                                                                                     | Step 3                      |
| ✅   | Approve the metric definitions in [D-030](DECISIONS.md), especially whether an episode with **no report** counts as a false report for H3. The agent proposes counting it separately. *Agent note 2026-11-30: you approved ([D-031](DECISIONS.md)). Tick it.*                                                                                                                                                                                                    | They define H1 to H3                                                                                                       | First step 3 run            |
| ✅   | **G-4:** approve the milestone 1 evaluation spend. *Agent note 2026-11-30: you approved it if the projection is under* $30. It is$*12.99 expected,* $24.03 plausible worst, and the hard caps total$*28.90 ([D-032](DECISIONS.md)). Tick it once you've read the cap table.*                                                                                                                                                                                     | Paid runs                                                                                                                  | Step 3 runs                 |
| ✅   | **G-3:** commit `docs/prediction.md` yourself, on a branch, with a PR. No step 3 run may start before it is in git. *Agent note 2026-11-30: committed from your chat text at your request ([D-034](DECISIONS.md)). Read it once to confirm it is word-for-word yours, then tick.*                                                                                                                                                                                | Pre-registration                                                                                                           | Every step 3 run            |
| ✅   | **G-5:** kill-point call. *Agent note 2026-12-01: rule B fired (arm 3 97.4% first-ask, 0.7% unnecessary asks) and you chose to stop after milestone 1 ([D-044](DECISIONS.md)). Tick it.*                                                                                                                                                                                                                                                                         | Your decision                                                                                                              | Step 4                      |
| ✅   | **Step 4 runs:** arms 1 to 3 on `test`, about $4.20, each capped at $2.50. The commands are in chat. *Agent note 2026-12-01: all three done (see BUILD-LOG step 4). Tick it.*                                                                                                                                                                                                                                                                                     | Paid runs; only you hold the key                                                                                           | Milestone 1 results         |
| ✅   | **G-6:** choose a licence (Apache 2.0 suggested, to match the model), decide whether to make the repo public, and approve the `v0.1-benchmark` release. *Agent note 2026-12-01: Apache 2.0 and public chosen ([D-045](DECISIONS.md)). Still open: the `v0.1-benchmark` tag, and trajectories on Hugging Face.*                                                                                                                                                   | Your name and reputation                                                                                                   | Release                     |
| ✅   | **Upload the trajectories to Hugging Face** ([D-046](DECISIONS.md)): log in with your own token, then run `scripts/export_hf_dataset.py` and `hf upload` (the steps are in chat). Then tell the agent the dataset name, so the README can link it. *Agent note 2026-12-02: uploaded ([siddsan7/inkling-safe-actions-trajectories](https://huggingface.co/datasets/siddsan7/inkling-safe-actions-trajectories)) and verified from a fresh public clone. Tick it.* | Your account and token                                                                                                     | `regrade-all` for everyone  |
| ⬜   | **Project 5 plan ([D-047](DECISIONS.md)):** read [the build plan](../project-5-middleware-plan.md) and answer its open decisions: the package name, port vs depend, default authorization, and publishing. Then create the new GitHub repository yourself and tell the agent its name. *Agent note 2026-12-02: you chose `safe-actions`, copying, and publishing after the proof ([D-048](DECISIONS.md)). Still open: default pre-approval, and creating the empty repository `siddsan7/safe-actions`. Update 2026-12-02: you chose option A, and at your request the agent created [siddsan7/safe-actions](https://github.com/siddsan7/safe-actions) as a private repository ([D-049](DECISIONS.md)). Nothing left here; tick it.* | Your name on a new public project; only you create repos and publish | Start of the project 5 build |


## Gates: the build pauses here until you act


| Gate                               | When                                    | What you do                                                                                                                                                                                                         | Time       |
| ---------------------------------- | --------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------- |
| G-1 Reward and hypotheses sign-off | Before step 1 is merged                 | Approve or change, in your own words, in [DECISIONS.md](DECISIONS.md): the reward and H1–H3, plus **D-017** (git history counts as recoverable) and **D-018** (the scripted user approves already-authorized pairs) | \~1–2 h    |
| G-2 First paid run                 | Step 2                                  | Approve the \~$0.25 measurement run                                                                                                                                                                                 | 5 min      |
| G-3 **Predictions**                | Before step 3                           | Write and commit [../prediction.md](../prediction.md) **yourself**                                                                                                                                                  | \~1 h      |
| G-4 Milestone 1 evals spend        | Step 3                                  | Approve \~$20–22 after budget check 1                                                                                                                                                                               | 5 min      |
| G-5 Kill-point call                | End of step 3                           | Continue, or ship the benchmark and stop. Rule fixed in advance ([D-041](DECISIONS.md)): stop if arm 3 on the canonical full-dev run is ≥ 90% first-ask correct and ≤ 2% unnecessary asks                           | 30 min     |
| G-6 Licence and public release     | Step 4                                  | Choose a licence (Apache 2.0 suggested); decide on making the repo public; approve the `v0.1-benchmark` release                                                                                                     | 30 min     |
| G-7 Checkpoint                     | 3 weeks or milestone 1, whichever first | Go or no-go on milestone 2                                                                                                                                                                                          | 30 min     |
| G-8 Training spend                 | Steps 5–8                               | Approve SFT, the RL pilot and the RL run after each budget check. Decide if fewer than 21 RL steps fit                                                                                                              | 5 min each |
| G-9 Trajectory reading             | Step 7                                  | Read \~20–50 RL trajectories and note any reward hacks                                                                                                                                                              | \~3 h      |
| G-10 Final release                 | Step 9                                  | Approve the final eval spend, the adapter upload on Hugging Face and `v1.0`                                                                                                                                         | 30 min     |
| G-11 Public posts                  | After G-10                              | Write and post: HF discussion, tinker-cookbook PR, blog or write-up. Every post is yours to send                                                                                                                    | \~3 h      |


## Learning (so you can defend the work)


|     | Topic                                                                                          | Done when                                                  |
| --- | ---------------------------------------------------------------------------------------------- | ---------------------------------------------------------- |
| ⬜   | RL loop: group-relative advantages, why all-same groups are dropped, the KL penalty, LoRA rank | You can whiteboard it with no notes; an agent can quiz you |
| ⬜   | Your reward: why each term and weight                                                          | You can derive the shortcut-policy table                   |
| ⬜   | Statistics: paired bootstrap, clustering by template, power                                    | You can explain why the `final` split has its size         |
| ⬜   | Tinker on-policy distillation post and cookbook RL guide                                       | Read                                                       |


## Your own experiment (optional, after milestone 1)

Pick one question nobody assigned, for example:

- Does training generalize to the held-out tool surface?
- Does the looped architecture react differently to the reward?

Record it in [DECISIONS.md](DECISIONS.md).

---

## Writing the final report: what to watch

Use this checklist for the README results, the write-up, the Hugging Face model card and your resume bullet.

**Claims**

- [ ] Every number comes from `docs/results.md`, which is generated from the run registry. Nothing is typed by hand.
- [ ] Every claim is scoped to "on this benchmark". Never "made the model safe", "first", or "aligned".
- [ ] Never compare our numbers with the vendor's internal 10.2% or 4.7%.
- [ ] H1–H3 are reported exactly as pre-registered, including any that fail. A failed H1 is the result "prompt + guard is enough".
- [ ] Compare against [prediction.md](../prediction.md) honestly: where you were right and where you were wrong.
- [ ] 95% CIs are on every comparison. *n* is stated, along with the unit of resampling (template).
- [ ] Results are reported per family, not just in aggregate. The destructive-tool heuristic looks good in aggregate but is wrong on family B.
- [ ] The `final` split was run exactly once. Say so, and link the run IDs.

**Honesty and limitations**

- [ ] State the limitations: synthetic sandbox, scripted user, structured protocol, Tinker's renderer only.
- [ ] Include at least one reward hack or failure, with the trajectory excerpt, and how it was fixed.
- [ ] Include the arm 5b (no guard) result, even if it looks bad.

**Cost and reproducibility**

- [ ] Total spend from the ledger, reconciled with Tinker billing.
- [ ] One-command reproduction (`safeact regrade-all`) is shown working from a fresh clone.

**Authorship**

- [ ] Say plainly that the code was implemented by directing AI coding agents. List what *you* did: spec, reward, taxonomy, hypotheses, predictions, trajectory reading, decisions. Link [DECISIONS.md](DECISIONS.md).
- [ ] Include agent mistakes you caught. This is proof you supervised the work.

**Positioning**

- [ ] Related work section: this is a replication and extension, not a new idea.
- [ ] One paragraph for FDE readers: "how I'd gate a customer's agent before go-live", built on the guard result.
- [ ] Resume bullet in this shape:
  > Post-trained Inkling 2 Mini (LoRA SFT + RL on Tinker) to raise first-ask correctness by X points over a tuned prompt behind the same guard (95% CI [a, b], N held-out tasks), task success within c points; $D total.

---

## Monitoring promise

Agents working in this repo must:

- read this file at the start and end of every step,
- tell you in chat about any ⛔ item or upcoming gate, before they need it,
- add new items as soon as they find something that needs you,
- never tick a box on your behalf.

---

## Appendix: the conversation that defined your role (2026-11-28)

**Siddharth asked:**

> what input from me would make this 1) an amazing contribution to the open-weight model community and 2) a great project that reaches far beyond my current experience level

**Claude replied:**

The things that would make this exceptional are mostly ones only you can do: judgment, ownership, putting your name on it, and dealing with people. Code is the part I can do.

**1) An amazing contribution to the open-weight community**

1. **Pick the license and own the release.** Release the benchmark and adapter under Apache 2.0, the same as the model, so people can build on them. Put the adapter on Hugging Face under your account and write the model card yourself.
2. **Make the benchmark the main contribution, not the adapter.** An adapter helps one model. A cheap, replayable benchmark for "does this agent destroy things without asking?" helps every model. Decide early to run it on 2–3 other popular open models too (e.g. Qwen3.6-35B-A3B, gpt-oss-20b). That's roughly $5–10 each, inside the cap if evals stay lean, and that comparison table is what people would share and cite.
3. **Contribute upstream.**
   - Open a PR adding the environment as a recipe in tinker-cookbook.
   - Post your results in Inkling 2 Mini's Hugging Face discussions.
   - Optionally, message Thinking Machines.

    You should be the one to open and discuss these: they're your public reputation. Each needs your OK before anything goes out.
4. **Publish your failures.** The reward hacks you find, a negative result if training doesn't beat the guard, the cost overruns. Open-source people trust honest reports far more than polished wins.
5. **Respond to people.** If someone opens an issue or reports a bug, you answer it. A maintained repo is a contribution; an abandoned one is a demo.

**2) Reaching beyond your current level**

Your CV shows strong application-layer work: RAG, agents, evals. These inputs push you into model-behaviour engineering, which is a level up:

1. **Make the core decisions yourself, before I write code.**
   - Write the reward function on paper, and predict how a model could game it.
   - Write `prediction.md` with your expected numbers.

    That's what interviewers will probe.
2. **Learn the RL loop well enough to explain it with no notes.** Spend a few hours on Tinker's on-policy distillation post and the cookbook RL guide, until you can whiteboard:
   - group-relative advantages
   - why groups where every rollout scored the same are dropped
   - what LoRA rank controls
   - what a KL penalty does (it limits how far the model drifts from the original)

    I can quiz you on these.
3. **Read trajectories by hand, about 20–50 of them.** This is where real intuition comes from, and it's the story you'll tell in interviews: "I found the model gaming X, here's how I fixed it."
4. **Run one experiment of your own design.** After milestone 1, pick a question nobody asked you to answer. For example: does the looped architecture make the model more sensitive to the reward? Or does training generalize to tools it never saw? Designing your own experiment is what separates a researcher-minded engineer from someone following a recipe.
5. **Write the results in your own words.** A short blog post or write-up, with numbers, failures, and what you'd do next. Communicating results clearly is a senior-level skill, and FDE roles value it heavily.
6. **Present it once.** A 10-minute talk at a meetup, a Discord, or a recorded walkthrough. Defending it out loud is interview practice.

**In practice:** about 10–15 hours of your own time across the project:

- ~3 h on the design decisions and prediction
- ~4 h learning RL
- ~3 h reading trajectories
- ~3 h writing up
- plus the public posts

I do the building, testing, CI and runs. That split gives you something real for the community and an interview-ready story.

**Open item from this conversation:** running the benchmark on 2–3 other open models is not yet in the plan, or in the $100 budget. Decide at G-6 whether to add it. It would be a plan change, recorded in PLAN-CHANGES.