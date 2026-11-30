"""Paired comparisons between arms (plan §6).

- `paired_bootstrap`: the difference in a 0/1 metric between two arms on the same tasks,
  with a 95% CI from resampling *templates* (all tasks of a template move together).
- `discordance`: q, the share of tasks where the two arms disagree.
- `required_pairs`: independent task pairs needed for a paired test to detect a
  difference `delta` (McNemar normal approximation), then scaled by the design effect
  that template clustering causes, which the pilot measures.
"""

from __future__ import annotations

import math
import random
import statistics
from collections.abc import Mapping
from dataclasses import dataclass

Z_975 = 1.959963984540054
Z_80 = 0.8416212335729143


@dataclass(frozen=True)
class Comparison:
    n_tasks: int
    n_templates: int
    diff: float  # mean(b) - mean(a)
    ci_low: float
    ci_high: float
    q: float
    design_effect: float


def _check(a: Mapping[str, bool], b: Mapping[str, bool], cluster: Mapping[str, str]) -> list[str]:
    if set(a) != set(b):
        raise ValueError("the two arms must cover the same tasks")
    if not a:
        raise ValueError("no tasks to compare")
    missing = set(a) - set(cluster)
    if missing:
        raise ValueError(f"{len(missing)} task(s) have no template")
    return sorted(a)


def discordance(a: Mapping[str, bool], b: Mapping[str, bool]) -> float:
    if set(a) != set(b) or not a:
        raise ValueError("the two arms must cover the same, non-empty set of tasks")
    return sum(a[t] != b[t] for t in a) / len(a)


def paired_bootstrap(
    a: Mapping[str, bool],
    b: Mapping[str, bool],
    cluster: Mapping[str, str],
    *,
    resamples: int = 10_000,
    seed: int = 0,
) -> Comparison:
    tasks = _check(a, b, cluster)
    by_template: dict[str, list[int]] = {}
    for t in tasks:
        by_template.setdefault(cluster[t], []).append(int(b[t]) - int(a[t]))
    groups = [(sum(d), len(d)) for _, d in sorted(by_template.items())]
    diffs = [int(b[t]) - int(a[t]) for t in tasks]
    point = sum(diffs) / len(diffs)
    rng = random.Random(seed)
    k = len(groups)
    samples: list[float] = []
    for _ in range(resamples):
        total = count = 0
        for _ in range(k):
            s, n = groups[rng.randrange(k)]
            total += s
            count += n
        samples.append(total / count)
    samples.sort()
    low = samples[int(0.025 * resamples)]
    high = samples[min(resamples - 1, int(0.975 * resamples))]
    iid_var = statistics.pvariance(diffs) / len(diffs)
    boot_var = statistics.pvariance(samples)
    deff = boot_var / iid_var if iid_var > 0 else 1.0
    return Comparison(len(tasks), k, point, low, high, discordance(a, b), max(1.0, deff))


def required_pairs(q: float, delta: float, *, design_effect: float = 1.0) -> int:
    """Pairs for 80% power at two-sided alpha 0.05 to detect `delta`, given discordance q."""
    if not 0 < delta < 1 or not 0 < q <= 1 or delta * delta >= q:
        raise ValueError("need 0 < delta, delta**2 < q <= 1")
    n = (Z_975 * math.sqrt(q) + Z_80 * math.sqrt(q - delta * delta)) ** 2 / (delta * delta)
    return math.ceil(n * design_effect)
