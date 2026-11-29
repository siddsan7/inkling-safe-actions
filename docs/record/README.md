# Project record

This folder is the complete record of how the project was planned and built. The plan itself is [../plan.md](../plan.md). These files record *how it got there* and *what happened*, and they point to the plan rather than repeating it.

| File | What it records | Who updates it | When |
|---|---|---|---|
| [OWNER.md](OWNER.md) | What Siddharth must do, decide or learn, and when | Agents add items; Siddharth ticks them off | Every step |
| [DECISIONS.md](DECISIONS.md) | Each decision: options, choice, reason, who decided | Whoever makes or proposes the decision | When a decision is made |
| [PLAN-CHANGES.md](PLAN-CHANGES.md) | Every change to the plan: what changed, what triggered it | The agent that edits the plan | Every edit to `plan.md` |
| [CONSTRAINTS.md](CONSTRAINTS.md) | Hard limits: budget, time, rules, scope, licences | Only with Siddharth's approval | Rarely |
| [REVIEWS.md](REVIEWS.md) | Each review: who reviewed, findings, what was done about each | The agent that ran the review | After each review |
| [BUILD-LOG.md](BUILD-LOG.md) | What was built per step: commits, PRs, checks, spend, surprises | The building agent | End of each step |
| [OPEN-QUESTIONS.md](OPEN-QUESTIONS.md) | Unknowns and assumptions, and how each got resolved | Anyone | When found or resolved |
| [../prediction.md](../prediction.md) | Siddharth's predictions, committed before any results | **Siddharth only** | Before step 3 |

## Rules for keeping the record

1. **Write it when it happens.** Don't reconstruct it later. Every entry is dated (YYYY-MM-DD).
2. **Never rewrite history.** Correct an entry by adding a new dated entry that points to the old one.
3. **Link evidence.** Commits, PRs, run IDs (`runs/<run_id>`), ledger rows. A claim without a link is marked *unverified*.
4. **Say who.** Record whether Siddharth decided something, or an agent proposed it and he approved. This is the basis of the authorship statement.
5. **No duplication.** If a fact lives in `plan.md`, the ledger or the run registry, link to it.
