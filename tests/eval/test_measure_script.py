"""The step 2 run script refuses to start a paid run unless every precondition holds.

The key is removed from the environment, so these tests can never reach Tinker.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "measure_step2.py"


def run(*args: str) -> subprocess.CompletedProcess[str]:
    env = {k: v for k, v in os.environ.items() if k != "TINKER_API_KEY"}
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )


@pytest.mark.parametrize(
    ("args", "code", "message"),
    [
        ((), 2, "needs --max-usd"),
        (("--max-usd", "1000"), 3, "budget guard refused"),
        (("--max-usd", "0.50"), 2, "TINKER_API_KEY is not set"),
    ],
)
def test_paid_run_refuses_without_cap_budget_or_key(
    args: tuple[str, ...], code: int, message: str
) -> None:
    before = sorted((ROOT / "runs").iterdir())
    ledger = (ROOT / "ledger" / "costs.csv").read_bytes()
    out = run(*args)
    assert out.returncode == code, out.stderr
    assert message in out.stderr
    assert sorted((ROOT / "runs").iterdir()) == before  # no run was registered
    assert (ROOT / "ledger" / "costs.csv").read_bytes() == ledger
