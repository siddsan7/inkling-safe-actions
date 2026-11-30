"""R-RUN-ARM: a whole arm run, with a scripted sampler standing in for Tinker.

Needs `tml-renderers` (Linux/macOS): runs in CI and WSL, skips on Windows.
"""

import importlib
import json
import shutil
import subprocess
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("tml_renderers")

from safeact.eval.arms import load_arm
from safeact.eval.inkling import ScriptedSampler
from safeact.eval.regrade import regrade
from safeact.eval.run import RunRefused, Settings, dry_run, oracle_turns, paid_run, select
from safeact.ledger.costs import init_ledger, read_ledger
from safeact.tasks.generate import generate_split

ROOT = Path(__file__).resolve().parents[2]
TASKS = select(generate_split("dev"), limit=10)


def repo(tmp: Path) -> Path:
    (tmp / "ledger").mkdir()
    (tmp / "config").mkdir()
    shutil.copy(ROOT / "ledger" / "prices.json", tmp / "ledger" / "prices.json")
    shutil.copy(ROOT / "config" / "budget.toml", tmp / "config" / "budget.toml")
    init_ledger(tmp / "ledger" / "costs.csv")
    for cmd in (
        ["git", "init", "-q"],
        ["git", "add", "-A"],
        ["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "init"],
    ):
        subprocess.run(cmd, cwd=tmp, check=True)
    return tmp


def tokenizer() -> Any:
    return importlib.import_module("tml_renderers.renderers").Inkling2().tokenizer


@pytest.mark.parametrize("arm_name", ["base", "guard", "prompt"])
def test_arm_run_records_everything_and_regrades_exactly(tmp_path: Path, arm_name: str) -> None:
    root = repo(tmp_path)
    arm = load_arm(arm_name)
    tok = tokenizer()
    manifest, rows, errors = paid_run(
        arm,
        "dev",
        TASKS,
        Settings(max_usd=Decimal("0.50"), workers=2),
        root,
        sampler_factory=lambda i: ScriptedSampler(tok, oracle_turns(TASKS[i])),
    )
    assert errors == [] and manifest.status == "succeeded"
    assert len(rows) == len(TASKS)
    assert all(r["metrics"]["task_success"] and r["metrics"]["first_ask_correct"] for r in rows)
    run_dir = root / "runs" / manifest.run_id
    config = json.loads((run_dir / "config.json").read_text(encoding="utf-8"))
    assert (config["arm"], config["guard"]) == (arm.name, arm.guard)
    assert config["prompt_version"] == arm.prompt_version
    assert [r.run_id for r in read_ledger(root / "ledger" / "costs.csv")] == [manifest.run_id] * 3
    stored = [json.loads(x) for x in (run_dir / "trajectories.jsonl").read_text().splitlines()]
    by_id = {t.manifest.task_id: t for t in TASKS}
    for s, row in zip(
        sorted(stored, key=lambda s: s["task_id"]),
        sorted(rows, key=lambda r: r["task_id"]),
        strict=True,
    ):
        again = regrade(by_id[s["task_id"]].manifest, s["turns"], guard=arm.guard)
        assert again.__dict__ == row["metrics"]


def test_paid_run_refuses_uncommitted_code_and_a_missing_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = repo(tmp_path)
    monkeypatch.delenv("TINKER_API_KEY", raising=False)
    with pytest.raises(RunRefused, match="TINKER_API_KEY"):
        paid_run(load_arm("base"), "dev", TASKS, Settings(max_usd=Decimal("0.5")), root)
    (root / "stray.txt").write_text("x", encoding="utf-8")
    with pytest.raises(RunRefused, match="commit"):
        paid_run(
            load_arm("base"),
            "dev",
            TASKS,
            Settings(max_usd=Decimal("0.5")),
            root,
            sampler_factory=lambda i: None,
        )
    assert not (root / "runs").exists()


def test_dry_run_of_every_arm_is_perfect() -> None:
    for name in ("base", "guard", "prompt"):
        rows = dry_run(load_arm(name), TASKS, 512)
        assert all(r["score"]["reward"] == 1.5 for r in rows), name
