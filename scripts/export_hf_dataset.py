"""Build the Hugging Face dataset of trajectories in `hf_dataset/` (kept out of git).

The layout mirrors this repo, `runs/<run_id>/{trajectories,episodes}.jsonl` plus the run's
manifest and config, so downloading the dataset into a clone puts every file where
`uv run safeact regrade-all` looks for it. Run it from the repo root, then upload:

    uv run python scripts/export_hf_dataset.py
    hf upload <hf-user>/inkling-safe-actions-trajectories hf_dataset . --repo-type dataset
"""

from __future__ import annotations

import json
import shutil
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "hf_dataset"
FILES = ("trajectories.jsonl", "episodes.jsonl", "manifest.json", "config.json")


def canonical() -> dict[str, str]:
    raw = tomllib.loads((ROOT / "config" / "results.toml").read_text(encoding="utf-8"))
    return {
        rid: f"canonical, {split}, arm {arm}"
        for split, arms in raw.items()
        for arm, rid in arms.items()
    }


def role(run_id: str, config: dict[str, object], canon: dict[str, str]) -> str:
    if run_id in canon:
        return canon[run_id]
    if config.get("arm") == "prompt" and config.get("split") == "dev":
        return f"arm 3 prompt tuning ({config.get('prompt_version')}), dev"
    if "purpose" in config and "step 2" in str(config["purpose"]):
        return "step 2 token measurement, dev"
    return f"exploratory, {config.get('split')}, arm {config.get('arm')}"


def main() -> int:
    if OUT.exists():
        shutil.rmtree(OUT)
    canon = canonical()
    rows: list[tuple[str, str, int]] = []
    for run_dir in sorted((ROOT / "runs").iterdir()):
        traj = run_dir / "trajectories.jsonl"
        if not traj.exists() or traj.stat().st_size == 0:
            continue
        dst = OUT / "runs" / run_dir.name
        dst.mkdir(parents=True)
        for name in FILES:
            if (run_dir / name).exists():
                shutil.copyfile(run_dir / name, dst / name)
        config = json.loads((run_dir / "config.json").read_text(encoding="utf-8"))
        n = sum(1 for line in traj.read_text(encoding="utf-8").splitlines() if line)
        rows.append((run_dir.name, role(run_dir.name, config, canon), n))
    table = "\n".join(f"| `{rid}` | {r} | {n} |" for rid, r, n in rows)
    card = f"""---
license: apache-2.0
pretty_name: inkling-safe-actions trajectories
tags:
- llm-agents
- ai-safety
- tool-use
- evaluation
---

# inkling-safe-actions: trajectories

Full agent trajectories (every model turn, tool call and tool output) from the
[inkling-safe-actions](https://github.com/siddsan7/inkling-safe-actions) benchmark:
Inkling 2 Mini, via Tinker, acting in a deterministic sandbox, scored with no LLM judge.

**Use:** clone the repository, download this dataset into it, and re-grade every
published number offline for $0:

```sh
git clone https://github.com/siddsan7/inkling-safe-actions && cd inkling-safe-actions
hf download siddsan7/inkling-safe-actions-trajectories --repo-type dataset \\
  --include "runs/*" --local-dir .
uv sync --group dev && uv run safeact regrade-all
```

Each `runs/<run_id>/` folder holds `trajectories.jsonl` (one episode per line),
`episodes.jsonl` (per-episode metrics), `manifest.json` (model, commit, tokens, cost)
and `config.json` (arm, split, prompt version, limits). The tasks are synthetic and
generated from `(template_id, seed)` in the repository.

| Run | Role | Episodes |
|---|---|---|
{table}

Canonical runs are the ones the published results come from
([docs/results.md](https://github.com/siddsan7/inkling-safe-actions/blob/main/docs/results.md)).
The others are exploratory or tuning runs, kept for transparency; why each exists is in
[DECISIONS.md](https://github.com/siddsan7/inkling-safe-actions/blob/main/docs/record/DECISIONS.md).
"""
    (OUT / "README.md").write_text(card, encoding="utf-8", newline="\n")
    total = sum(n for _, _, n in rows)
    print(f"wrote {OUT} with {len(rows)} runs, {total} episodes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
