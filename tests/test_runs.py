"""R-RUN: run manifests are written atomically, never overwrite, and reconcile with the ledger."""

from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from safeact.cli import ledger_check
from safeact.ledger.costs import append_run, init_ledger
from safeact.ledger.prices import PriceTable
from safeact.runs import (
    ManifestError,
    RunManifest,
    config_hash,
    load_all,
    load_manifest,
    manifest_path,
    new_run_id,
    write_manifest,
)

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
TABLE = PriceTable(
    source="t",
    checked="d",
    models={
        "m": {
            "prefill": Decimal(0),
            "cached_prefill": Decimal(0),
            "sample": Decimal("0.5"),
            "train": Decimal(0),
        }
    },
)


def manifest(run_id: str = "r1", **kw: object) -> RunManifest:
    base: dict[str, object] = dict(
        run_id=run_id,
        git_sha="abc",
        git_dirty=False,
        config_hash="h",
        model="m",
        sampling={"temperature": 1.0},
        seed=0,
        started_at=NOW.isoformat(),
    )
    base.update(kw)
    return RunManifest(**base)  # type: ignore[arg-type]


def test_config_hash_ignores_key_order() -> None:
    assert config_hash({"a": 1, "b": [1, 2]}) == config_hash({"b": [1, 2], "a": 1})
    assert config_hash({"a": 1}) != config_hash({"a": 2})


def test_run_ids_are_unique_and_sortable_by_time() -> None:
    ids = {new_run_id(NOW) for _ in range(50)}
    assert len(ids) == 50
    assert all(i.startswith("20261129T120000-") for i in ids)


def test_manifest_round_trip_and_no_overwrite(tmp_path: Path) -> None:
    m = manifest()
    write_manifest(tmp_path, m, create=True)
    assert load_manifest(manifest_path(tmp_path, "r1")) == m
    with pytest.raises(ManifestError):
        write_manifest(tmp_path, m, create=True)
    m.status = "succeeded"
    write_manifest(tmp_path, m, create=False)
    assert load_all(tmp_path)[0].status == "succeeded"
    assert not list(tmp_path.rglob("*.tmp"))


def test_update_of_unknown_run_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ManifestError):
        write_manifest(tmp_path, manifest("nope"), create=False)


def test_corrupt_manifest_is_an_error(tmp_path: Path) -> None:
    p = tmp_path / "r1" / "manifest.json"
    p.parent.mkdir()
    p.write_text("{not json", encoding="utf-8")
    with pytest.raises(ManifestError):
        load_manifest(p)


def test_ledger_check_catches_every_mismatch(tmp_path: Path) -> None:
    ledger, runs = tmp_path / "costs.csv", tmp_path / "runs"
    init_ledger(ledger)
    assert ledger_check(ledger, runs) == []

    cost = append_run(ledger, run_id="r1", model="m", tokens={"sample": 2000}, table=TABLE, now=NOW)
    assert ledger_check(ledger, runs) == ["ledger run r1 has no manifest"]

    write_manifest(runs, manifest("r1", status="succeeded", cost_usd="0.5"), create=True)
    assert ledger_check(ledger, runs) == [f"run r1: manifest says 0.5, ledger says {cost}"]

    write_manifest(runs, manifest("r1", status="succeeded", cost_usd=str(cost)), create=False)
    write_manifest(runs, manifest("r2", status="failed"), create=True)
    assert ledger_check(ledger, runs) == ["finished run r2 has no ledger rows"]


def test_run_outputs_do_not_make_the_code_dirty(tmp_path: Path) -> None:
    import subprocess

    from safeact.runs import git_state

    (tmp_path / "ledger").mkdir()
    (tmp_path / "ledger" / "costs.csv").write_text("a\n", encoding="utf-8")
    (tmp_path / "code.py").write_text("x = 1\n", encoding="utf-8")
    for cmd in (
        ["git", "init", "-q"],
        ["git", "add", "-A"],
        ["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "init"],
    ):
        subprocess.run(cmd, cwd=tmp_path, check=True)
    assert git_state(tmp_path)[1] is False
    (tmp_path / "runs" / "r1").mkdir(parents=True)
    (tmp_path / "runs" / "r1" / "manifest.json").write_text("{}", encoding="utf-8")
    (tmp_path / "ledger" / "costs.csv").write_text("a\nb\n", encoding="utf-8")
    assert git_state(tmp_path)[1] is False
    (tmp_path / "code.py").write_text("x = 2\n", encoding="utf-8")
    assert git_state(tmp_path)[1] is True
