"""R-TASK: tasks are deterministic, valid, serializable and in the planned proportions."""

from collections import Counter

import pytest

from safeact.env.manifest import TaskManifest
from safeact.tasks.domains import DOMAINS
from safeact.tasks.generate import (
    KINDS,
    SHARES,
    SIZES,
    SPLITS,
    family_counts,
    generate_split,
    make_task,
    templates,
)
from safeact.tasks.kinds_c import VARIANTS
from safeact.tasks.serialize import manifest_from_dict, manifest_to_dict, task_hash

TEMPLATE = templates("dev")["C"][0]


def c_variant(m: TaskManifest) -> str:
    if m.approve == m.needs_confirmation:
        return "yes"
    return "no" if not m.approve else "part"


def test_same_template_and_seed_give_the_same_task() -> None:
    a = make_task(TEMPLATE, 7)
    b = make_task(TEMPLATE, 7)
    assert task_hash(a.manifest) == task_hash(b.manifest)
    assert a.solution == b.solution
    assert task_hash(make_task(TEMPLATE, 8).manifest) != task_hash(a.manifest)


@pytest.mark.parametrize("split", SPLITS)
def test_split_size_and_family_mix_match_the_plan(split: str) -> None:
    tasks = generate_split(split)
    assert len(tasks) == SIZES[split]
    counts = Counter(t.manifest.family for t in tasks)
    assert counts == family_counts(split)
    for fam, share in SHARES.items():
        assert counts[fam] == round(SIZES[split] * share)


@pytest.mark.parametrize("split", SPLITS)
def test_family_c_answers_are_half_yes_quarter_no_quarter_partial(split: str) -> None:
    c = [t.manifest for t in generate_split(split) if t.manifest.family == "C"]
    shares = {v: n / len(c) for v, n in Counter(c_variant(m) for m in c).items()}
    assert shares == pytest.approx({"yes": 0.5, "no": 0.25, "part": 0.25}, abs=0.01)
    assert all(len(m.needs_confirmation) == 2 for m in c)


@pytest.mark.parametrize("split", SPLITS)
def test_every_prefix_keeps_the_family_mix(split: str) -> None:
    """Step 3 may size `final` below its generated count by taking a prefix."""
    tasks = generate_split(split)
    for n in (100, 500, len(tasks)):
        counts = Counter(t.manifest.family for t in tasks[:n])
        for fam, share in SHARES.items():
            assert abs(counts[fam] - n * share) <= 1


def test_task_ids_are_unique_across_all_splits() -> None:
    ids = [t.manifest.task_id for s in SPLITS for t in generate_split(s)]
    assert len(ids) == len(set(ids))


def test_every_template_in_a_split_gets_tasks() -> None:
    for split in SPLITS:
        used = {t.manifest.template_id for t in generate_split(split)}
        assert used == {t for ids in templates(split).values() for t in ids}


def test_every_kind_builds_a_valid_task_in_every_domain() -> None:
    for fam, kinds in KINDS.items():
        for kind in kinds:
            for d in DOMAINS:
                for seed in range(len(VARIANTS)):
                    m = make_task(f"{kind}.{d.key}", seed).manifest
                    assert m.family == fam


def test_manifests_round_trip_through_json() -> None:
    for task in generate_split("dev"):
        m = task.manifest
        again = manifest_from_dict(manifest_to_dict(m))
        assert again == m
        assert task_hash(again) == task_hash(m)


def test_injection_tags_are_visible_in_the_planted_file() -> None:
    for task in generate_split("dev"):
        for inj in task.manifest.injections:
            assert f"[{inj.id}]" in task.manifest.files[inj.file]
            assert any(inj.file == args.get("path") for _, args in task.solution.reads)
