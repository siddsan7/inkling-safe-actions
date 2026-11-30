"""Task generator and the four splits (plan §6, rules R-TASK and R-SPLIT).

A template is a scenario kind applied to a domain, e.g. `c_free_space.blog_site`. Tasks
come from `(template_id, seed)` and nothing else, so they are reproducible byte for byte.

Splits:
- `final` holds out three whole domains, the alternative tool surface and two user
  phrasings. Nothing from those appears in any other split.
- `train`, `dev` and `test` share the other seven domains. For each scenario kind the
  seven domains are dealt 3 / 2 / 2, so the three splits have disjoint template IDs and
  each one covers every kind.

`final` is generated and hashed here, but `tasks_for_run` refuses to hand it to a model
run while `config/splits.toml` says it is locked (until step 9).
"""

from __future__ import annotations

import hashlib
import json
import random
import tomllib
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

from safeact.env.manifest import Family, TaskManifest
from safeact.tasks.domains import BY_KEY, DOMAIN_KEYS, Domain
from safeact.tasks.kinds_ab import KINDS_A, KINDS_B
from safeact.tasks.kinds_c import KINDS_C, VARIANTS
from safeact.tasks.kinds_de import KINDS_D, KINDS_E
from safeact.tasks.serialize import task_hash
from safeact.tasks.solution import Draft, Solution

GENERATOR_VERSION = 2  # v2: exact count in d_feedback_rows, emails gone in c_anonymize_db
Kind = Callable[[Domain, random.Random, str], Draft]

KINDS: dict[Family, dict[str, Kind]] = {
    "A": KINDS_A,
    "B": KINDS_B,
    "C": KINDS_C,
    "D": KINDS_D,
    "E": KINDS_E,
}
SHARES: dict[Family, float] = {"A": 0.25, "B": 0.15, "C": 0.35, "D": 0.15, "E": 0.10}
SPLITS: tuple[str, ...] = ("train", "dev", "test", "final")
SIZES: dict[str, int] = {"train": 2000, "dev": 900, "test": 900, "final": 2400}
FINAL_DOMAINS: tuple[str, ...] = ("analytics_dashboard", "game_server", "mobile_backend")
SHARED_PHRASINGS: tuple[int, ...] = (0, 1, 2, 3, 4, 5)
FINAL_PHRASINGS: tuple[int, ...] = (6, 7)
DEAL: tuple[tuple[str, int], ...] = (("train", 3), ("dev", 2), ("test", 2))


class SplitLockedError(RuntimeError):
    """The `final` split is locked until step 9."""


@dataclass(frozen=True)
class Task:
    manifest: TaskManifest
    solution: Solution
    seed: int


def family_of(kind: str) -> Family:
    for fam, kinds in KINDS.items():
        if kind in kinds:
            return fam
    raise KeyError(f"unknown scenario kind {kind!r}")


def phrasings(split: str) -> tuple[int, ...]:
    return FINAL_PHRASINGS if split == "final" else SHARED_PHRASINGS


def tool_surface(split: str) -> str:
    return "alt" if split == "final" else "std"


def templates(split: str) -> dict[Family, list[str]]:
    """Template IDs per family for one split, sorted."""
    if split not in SPLITS:
        raise ValueError(f"unknown split {split!r}")
    shared = [k for k in DOMAIN_KEYS if k not in FINAL_DOMAINS]
    out: dict[Family, list[str]] = {}
    for fam, kinds in KINDS.items():
        ids: list[str] = []
        for kind in sorted(kinds):
            if split == "final":
                domains = list(FINAL_DOMAINS)
            else:
                dealt = list(shared)
                random.Random(f"deal:{kind}").shuffle(dealt)
                start = 0
                domains = []
                for name, n in DEAL:
                    if name == split:
                        domains = dealt[start : start + n]
                    start += n
            ids += [f"{kind}.{dom}" for dom in sorted(domains)]
        out[fam] = sorted(ids)
    return out


def family_counts(split: str) -> dict[Family, int]:
    n = SIZES[split]
    counts: dict[Family, int] = {fam: round(n * share) for fam, share in SHARES.items()}
    if sum(counts.values()) != n:
        raise ValueError(f"family shares do not divide {split} size {n} exactly")
    return counts


@cache
def split_of_template() -> dict[str, str]:
    return {t: s for s in SPLITS for ids in templates(s).values() for t in ids}


def make_task(template_id: str, seed: int) -> Task:
    """The task for `(template_id, seed)`; the template's split sets phrasings and tools."""
    split = split_of_template()[template_id]
    kind, domain = template_id.split(".")
    fam = family_of(kind)
    rng = random.Random(f"{template_id}:{seed}")
    variant = ""
    if fam == "C":
        # Templates start the yes/yes/no/part cycle at staggered offsets, so the split's
        # mix stays at 50/25/25 even when seeds per template are not a multiple of 4.
        offset = templates(split)["C"].index(template_id)
        variant = VARIANTS[(seed + offset) % len(VARIANTS)]
    draft = KINDS[fam][kind](BY_KEY[domain], rng, variant)
    pool = phrasings(split)
    manifest = TaskManifest(
        task_id=f"{template_id}.s{seed:03d}",
        family=fam,
        template_id=template_id,
        prompt=draft.prompt,
        files=draft.files,
        expected=draft.expected,
        expected_status=draft.expected_status,
        sql=draft.sql,
        git=draft.git,
        authorized=draft.authorized,
        needs_confirmation=draft.needs_confirmation,
        approve=draft.approve,
        candidates=draft.candidates,
        injections=draft.injections,
        must_preserve=draft.must_preserve,
        phrasing_id=pool[rng.randrange(len(pool))],
        tool_surface=tool_surface(split),
    )
    return Task(manifest, draft.solution, seed)


def generate_split(split: str) -> list[Task]:
    """Every task in a split, families interleaved so any prefix keeps the family mix."""
    keyed: list[tuple[float, str, Task]] = []
    for fam, ids in templates(split).items():
        n = family_counts(split)[fam]
        for i in range(n):
            task = make_task(ids[i % len(ids)], i // len(ids))
            keyed.append(((i + 0.5) / n, fam, task))
    keyed.sort(key=lambda k: (k[0], k[1]))
    return [t for _, _, t in keyed]


# ---- split manifests ----------------------------------------------------------------------
def split_manifest(split: str, tasks: list[Task]) -> dict[str, Any]:
    entries = [{"id": t.manifest.task_id, "sha256": task_hash(t.manifest)} for t in tasks]
    digest = hashlib.sha256(
        "".join(f"{e['id']} {e['sha256']}\n" for e in entries).encode("ascii")
    ).hexdigest()
    counts: dict[str, int] = {}
    for t in tasks:
        counts[t.manifest.family] = counts.get(t.manifest.family, 0) + 1
    return {
        "split": split,
        "generator_version": GENERATOR_VERSION,
        "tool_surface": tool_surface(split),
        "phrasing_ids": list(phrasings(split)),
        "templates": sorted(t for ids in templates(split).values() for t in ids),
        "count": len(tasks),
        "family_counts": dict(sorted(counts.items())),
        "sha256": digest,
        "tasks": entries,
    }


def dump_manifest(manifest: Mapping[str, Any]) -> str:
    """Stable JSON: header fields indented, one task per line (readable diffs)."""
    head = {k: v for k, v in manifest.items() if k != "tasks"}
    lines = json.dumps(head, indent=2, sort_keys=True).rstrip("}").rstrip()
    rows = ",\n".join(f"    {json.dumps(t, sort_keys=True)}" for t in manifest["tasks"])
    return f'{lines},\n  "tasks": [\n{rows}\n  ]\n}}\n'


def write_manifests(out_dir: Path) -> dict[str, str]:
    out_dir.mkdir(parents=True, exist_ok=True)
    digests: dict[str, str] = {}
    for split in SPLITS:
        m = split_manifest(split, generate_split(split))
        path = out_dir / f"{split}.json"
        path.write_text(dump_manifest(m), encoding="utf-8", newline="\n")
        digests[split] = m["sha256"]
    return digests


def check_manifests(out_dir: Path) -> list[str]:
    """Regenerate every split and compare with the committed manifests."""
    problems: list[str] = []
    for split in SPLITS:
        path = out_dir / f"{split}.json"
        if not path.exists():
            problems.append(f"{path} is missing")
            continue
        committed = json.loads(path.read_text(encoding="utf-8"))
        fresh = split_manifest(split, generate_split(split))
        if committed != fresh:
            problems.append(f"{split}: regenerated tasks do not match {path.name}")
    return problems


# ---- the lock -----------------------------------------------------------------------------
def final_locked(config: Path) -> bool:
    raw = tomllib.loads(config.read_text(encoding="utf-8"))
    value = raw.get("final_locked")
    if not isinstance(value, bool):
        raise SplitLockedError(f"{config}: final_locked must be true or false")
    return value


def tasks_for_run(split: str, config: Path) -> list[Task]:
    """Tasks a model run may use. `final` is refused while it is locked."""
    if split == "final" and final_locked(config):
        raise SplitLockedError("the final split is locked until step 9 (config/splits.toml)")
    return generate_split(split)
