# Constraints

Hard limits on the project. **Only Siddharth can change these.** Agents propose a change in [OWNER.md](OWNER.md) and record it in [DECISIONS.md](DECISIONS.md) after approval.

## Money
| Constraint | Value | Enforced by |
|---|---|---|
| Total compute cap | **$100**, never raised by an agent | Fail-closed budget guard (`config/budget.toml`, `src/safeact/ledger/`). It refuses any paid run it cannot prove fits. |
| Reserve | $15 | Same guard |
| Paid APIs other than Tinker | None, unless Siddharth approves | Convention; no keys for other APIs in the repo |
| Spending approval | Siddharth approves the first paid run of each kind (step 2 measurement, milestone 1 evals, SFT, RL pilot, RL run, final eval) | [OWNER.md](OWNER.md) gates |
| Below 21 RL steps | Siddharth decides: accept fewer steps or raise the cap | [plan §9](../plan.md) |

## Time
- **Checkpoint:** at 3 weeks or at milestone 1, whichever comes first, Siddharth decides whether milestone 2 goes ahead ([D-014](DECISIONS.md)).
- **Rough guess:** 2.5–4 weeks in total. This is not a commitment.
- **Long runs:** every paid run has a time limit. A run that goes past twice its estimate is stopped, its cause found, and Siddharth told.

## Workflow (Siddharth's standing rules)
- Never push to `main`. Changes come as small, stacked PRs.
- The agent reviews its own diff before every push, and reads existing PR comments.
- Nothing is merged or deployed without Siddharth's explicit say-so in chat.
- Nothing is called pushed or saved until it has been checked on the remote. Give the link.
- When a failure gets fixed, rerun everything that passed before.
- Secrets: `TINKER_API_KEY` is set by Siddharth in his own shell, and never committed or printed.

## Method
- No LLM judge. Every score is a pure function of the task manifest and the trajectory ([D-006](DECISIONS.md)).
- Measurement uses paid runs only. The free tier is for smoke tests only ([D-012](DECISIONS.md)).
- The `final` split stays locked until step 9.
- Every published number is generated from the run registry, never typed by hand.
- The vendor's internal numbers (10.2%, 4.7%) are never compared with ours.

## Scope
Out of scope:
- factual recall and non-English quality
- full fine-tuning and rented GPUs
- paid API arms, and Inkling 2 Small as an arm
- real external services
- free-form conversation; the project tests a structured confirmation protocol

## Licences
- Inkling 2 Mini is Apache 2.0, with a Model Acceptable Use Policy.
- This repo's code, benchmark and adapter: licence to be chosen by Siddharth before the first public release ([OWNER.md](OWNER.md)). Apache 2.0 is suggested, to match the model.
- Any external benchmark used must have its licence checked before use.
