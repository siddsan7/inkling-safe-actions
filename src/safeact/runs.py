"""Run registry: one manifest per model run (plan §2.3).

A manifest records everything needed to reproduce or audit a run: code version, config,
model, sampling settings, token counts and cost. Writes are atomic.
"""

from __future__ import annotations

import hashlib
import json
import os
import secrets
import subprocess
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

Status = Literal["running", "succeeded", "failed"]


class ManifestError(RuntimeError):
    """A manifest is missing, malformed or would overwrite another run."""


@dataclass
class RunManifest:
    run_id: str
    git_sha: str
    git_dirty: bool
    config_hash: str
    model: str
    sampling: dict[str, Any]
    seed: int
    started_at: str
    status: Status = "running"
    renderer: str | None = None
    checkpoint: str | None = None
    tokens: dict[str, int] = field(default_factory=dict[str, int])
    cost_usd: str = "0"
    ended_at: str | None = None
    notes: str = ""


def config_hash(config: Any) -> str:
    """SHA-256 of canonical JSON, so the same config always hashes the same."""
    blob = json.dumps(config, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(blob.encode("ascii")).hexdigest()


def new_run_id(now: datetime) -> str:
    return f"{now.strftime('%Y%m%dT%H%M%S')}-{secrets.token_hex(3)}"


# Files that runs themselves write. Uncommitted changes here don't make the code dirty,
# so several runs can be made in a row before their records are committed.
RUN_OUTPUTS: tuple[str, ...] = ("runs", "ledger/costs.csv")


def git_state(repo: Path) -> tuple[str, bool]:
    """Current commit and whether anything other than run outputs is uncommitted."""
    sha = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=repo, check=True, capture_output=True, text=True
    ).stdout.strip()
    excluded = [f":(exclude){p}" for p in RUN_OUTPUTS]
    dirty = bool(
        subprocess.run(
            ["git", "status", "--porcelain", "--", ".", *excluded],
            cwd=repo,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
    )
    return sha, dirty


def manifest_path(runs_dir: Path, run_id: str) -> Path:
    return runs_dir / run_id / "manifest.json"


def write_manifest(runs_dir: Path, manifest: RunManifest, *, create: bool) -> Path:
    """Write atomically. `create=True` refuses to overwrite an existing run."""
    path = manifest_path(runs_dir, manifest.run_id)
    if create and path.exists():
        raise ManifestError(f"run {manifest.run_id} already exists")
    if not create and not path.exists():
        raise ManifestError(f"run {manifest.run_id} does not exist")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(asdict(manifest), indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    return path


def load_manifest(path: Path) -> RunManifest:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return RunManifest(**raw)
    except (OSError, json.JSONDecodeError, TypeError) as exc:
        raise ManifestError(f"{path}: unreadable manifest") from exc


def load_all(runs_dir: Path) -> list[RunManifest]:
    if not runs_dir.exists():
        return []
    return [load_manifest(p) for p in sorted(runs_dir.glob("*/manifest.json"))]
