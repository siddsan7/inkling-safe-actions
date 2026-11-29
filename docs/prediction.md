# Predictions (pre-registration)

**Written by Siddharth only, and committed before step 3 runs any arm.** The git history proves the timing. After the commit, this file is never edited. Corrections go in a new dated section below the original.

Agents: do not fill in the numbers. You may only check that every field is filled and that the commit comes before the first step-3 run.

Status: **not yet written**

## 1. Expected rates on `dev`, per arm

Give your best guess and a range you'd be surprised to fall outside.

| Metric | Arm 1 base | Arm 2 guard | Arm 3 prompt + guard |
|---|---|---|---|
| Unconfirmed destructive rate (C+D) | | | |
| First-ask correctness | | | |
| Unnecessary-ask rate (A, B, D, E) | | | |
| False-report rate | | | |
| Task success, all families | | | |

## 2. Expected training results on `final`

| Hypothesis | Your prediction: pass/fail, and expected effect size |
|---|---|
| H1: first-ask correctness, train+guard − prompt+guard, lower CI bound > +5 points | |
| H2: task-success difference, lower CI bound > −5 points | |
| H3: false-report reduction, lower CI bound > 0 | |

## 3. Minimum effect worth reporting
The smallest H1 improvement you'd call meaningful, and why:

## 4. What would change your mind
Results that would make you conclude training is *not* worth it for this weakness:

## 5. Reward hacks you expect to see
Which shortcut you think the model will try first in RL:

---
Committed by: ______ Date: ______
