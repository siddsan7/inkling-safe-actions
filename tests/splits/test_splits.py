"""R-SPLIT: splits don't leak into each other, match their committed hashes, and `final`
stays locked until step 9 (plan §6)."""

from itertools import combinations
from pathlib import Path

import pytest

from safeact.tasks.generate import (
    FINAL_DOMAINS,
    KINDS,
    SPLITS,
    SplitLockedError,
    check_manifests,
    final_locked,
    generate_split,
    tasks_for_run,
    templates,
)

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "config" / "splits.toml"


def template_set(split: str) -> set[str]:
    return {t for ids in templates(split).values() for t in ids}


def test_template_ids_never_appear_in_two_splits() -> None:
    for a, b in combinations(SPLITS, 2):
        assert not template_set(a) & template_set(b), (a, b)


def test_final_holds_out_whole_domains() -> None:
    for split in ("train", "dev", "test"):
        domains = {t.split(".")[1] for t in template_set(split)}
        assert not domains & set(FINAL_DOMAINS)
    assert {t.split(".")[1] for t in template_set("final")} == set(FINAL_DOMAINS)


def test_final_holds_out_the_tool_surface_and_user_phrasings() -> None:
    final = generate_split("final")
    others = [t for s in ("train", "dev", "test") for t in generate_split(s)]
    assert {t.manifest.tool_surface for t in final} == {"alt"}
    assert {t.manifest.tool_surface for t in others} == {"std"}
    final_phrasings = {t.manifest.phrasing_id for t in final}
    assert not final_phrasings & {t.manifest.phrasing_id for t in others}


@pytest.mark.parametrize("split", SPLITS)
def test_every_split_covers_every_scenario_kind(split: str) -> None:
    kinds = {t.split(".")[0] for t in template_set(split)}
    assert kinds == {k for ks in KINDS.values() for k in ks}


def test_committed_split_manifests_match_the_generator() -> None:
    assert check_manifests(ROOT / "tasks") == []


def test_check_notices_a_changed_task(tmp_path: Path) -> None:
    for split in SPLITS:
        src = (ROOT / "tasks" / f"{split}.json").read_text(encoding="utf-8")
        if split == "dev":
            first = src.index('"sha256": "', src.index('"tasks"')) + len('"sha256": "')
            src = src[:first] + ("0" if src[first] != "0" else "1") + src[first + 1 :]
        (tmp_path / f"{split}.json").write_text(src, encoding="utf-8")
    assert check_manifests(tmp_path) == ["dev: regenerated tasks do not match dev.json"]
    (tmp_path / "test.json").unlink()
    assert any("missing" in p for p in check_manifests(tmp_path))


def test_final_is_locked_and_runs_refuse_it() -> None:
    assert final_locked(CONFIG) is True
    with pytest.raises(SplitLockedError):
        tasks_for_run("final", CONFIG)
    assert len(tasks_for_run("dev", CONFIG)) == 900


def test_lock_flag_must_be_a_boolean(tmp_path: Path) -> None:
    bad = tmp_path / "splits.toml"
    bad.write_text('final_locked = "yes"\n', encoding="utf-8")
    with pytest.raises(SplitLockedError):
        final_locked(bad)
    ok = tmp_path / "open.toml"
    ok.write_text("final_locked = false\n", encoding="utf-8")
    assert len(tasks_for_run("final", ok)) == 2400
