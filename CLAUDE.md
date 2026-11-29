# Agent rules for this repo

The plan is [docs/plan.md](docs/plan.md). The project record is [docs/record/](docs/record/README.md).

## Keep the record (every step, no exceptions)
- **At the start and end of every step,** read [docs/record/OWNER.md](docs/record/OWNER.md). Tell Siddharth in chat about any ⛔ item, and any gate coming up in the next step, **before** you need it.
- **When something needs Siddharth,** add it to OWNER.md immediately, and say so in chat. Never tick an owner box yourself.
- **Decision made or proposed** → add it to [DECISIONS.md](docs/record/DECISIONS.md), with who decided.
- **`plan.md` edited** → add an entry to [PLAN-CHANGES.md](docs/record/PLAN-CHANGES.md) in the same commit.
- **Step finished** → write its [BUILD-LOG.md](docs/record/BUILD-LOG.md) entry: tests run and their results, run IDs, spend from the ledger.
- **Review run** → record it in [REVIEWS.md](docs/record/REVIEWS.md) with a disposition for every finding.
- **Unknown found or resolved** → update [OPEN-QUESTIONS.md](docs/record/OPEN-QUESTIONS.md).
- Never rewrite past entries. Add a dated correction instead.

## Hard rules
- [CONSTRAINTS.md](docs/record/CONSTRAINTS.md) is binding. In particular:
  - $100 cap, and no paid run without Siddharth's approval at its gate
  - never push to `main`
  - never merge
  - never handle `TINKER_API_KEY`
- Never write or edit the predictions in `docs/prediction.md`. Only Siddharth writes them.
- The `final` split stays locked until step 9.
- Published numbers come from the run registry, never typed by hand.
