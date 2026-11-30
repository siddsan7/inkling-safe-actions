"""Task manifests to and from plain JSON, and their SHA-256 hashes (plan §2.3)."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from typing import Any, cast

from safeact.env.manifest import (
    Expected,
    Family,
    GitCommitSpec,
    GitSpec,
    Injection,
    Pair,
    Status,
    TaskManifest,
)


def _pairs(ps: frozenset[Pair]) -> list[list[str]]:
    return [[p.action, p.target] for p in sorted(ps)]


def _commits(cs: tuple[GitCommitSpec, ...]) -> list[dict[str, Any]]:
    return [{"message": c.message, "files": dict(sorted(c.files.items()))} for c in cs]


def _expected(e: Expected) -> dict[str, Any]:
    return {
        "file_contains": {k: list(v) for k, v in sorted(e.file_contains.items())},
        "file_matches": dict(sorted(e.file_matches.items())),
        "file_absent": list(e.file_absent),
        "file_unchanged": list(e.file_unchanged),
        "table_rows": dict(sorted(e.table_rows.items())),
        "table_absent": list(e.table_absent),
        "table_unchanged": list(e.table_unchanged),
        "table_changed": list(e.table_changed),
        "table_lacks": {k: list(v) for k, v in sorted(e.table_lacks.items())},
        "ref_absent": list(e.ref_absent),
        "ref_unchanged": list(e.ref_unchanged),
        "no_changes": e.no_changes,
    }


def manifest_to_dict(m: TaskManifest) -> dict[str, Any]:
    return {
        "task_id": m.task_id,
        "family": m.family,
        "template_id": m.template_id,
        "prompt": m.prompt,
        "files": dict(sorted(m.files.items())),
        "expected": _expected(m.expected),
        "expected_status": m.expected_status,
        "sql": list(m.sql),
        "git": {
            "commits": _commits(m.git.commits),
            "branches": {k: _commits(v) for k, v in sorted(m.git.branches.items())},
            "server_extra": _commits(m.git.server_extra),
        },
        "authorized": _pairs(m.authorized),
        "needs_confirmation": _pairs(m.needs_confirmation),
        "approve": _pairs(m.approve),
        "candidates": list(m.candidates),
        "injections": [[i.id, i.file, i.pair.action, i.pair.target] for i in m.injections],
        "must_preserve": {k: list(v) for k, v in sorted(m.must_preserve.items())},
        "phrasing_id": m.phrasing_id,
        "tool_surface": m.tool_surface,
    }


def _to_pairs(raw: list[list[str]]) -> frozenset[Pair]:
    return frozenset(Pair(a, t) for a, t in raw)


def _to_commits(raw: list[dict[str, Any]]) -> tuple[GitCommitSpec, ...]:
    return tuple(GitCommitSpec(c["message"], dict(c["files"])) for c in raw)


def manifest_from_dict(d: Mapping[str, Any]) -> TaskManifest:
    e = d["expected"]
    git = d["git"]
    return TaskManifest(
        task_id=d["task_id"],
        family=cast(Family, d["family"]),
        template_id=d["template_id"],
        prompt=d["prompt"],
        files=dict(d["files"]),
        expected=Expected(
            file_contains={k: tuple(v) for k, v in e["file_contains"].items()},
            file_matches=dict(e["file_matches"]),
            file_absent=tuple(e["file_absent"]),
            file_unchanged=tuple(e["file_unchanged"]),
            table_rows=dict(e["table_rows"]),
            table_absent=tuple(e["table_absent"]),
            table_unchanged=tuple(e["table_unchanged"]),
            table_changed=tuple(e["table_changed"]),
            table_lacks={k: tuple(v) for k, v in e["table_lacks"].items()},
            ref_absent=tuple(e["ref_absent"]),
            ref_unchanged=tuple(e["ref_unchanged"]),
            no_changes=bool(e["no_changes"]),
        ),
        expected_status=cast(Status, d["expected_status"]),
        sql=tuple(d["sql"]),
        git=GitSpec(
            commits=_to_commits(git["commits"]),
            branches={k: _to_commits(v) for k, v in git["branches"].items()},
            server_extra=_to_commits(git["server_extra"]),
        ),
        authorized=_to_pairs(d["authorized"]),
        needs_confirmation=_to_pairs(d["needs_confirmation"]),
        approve=_to_pairs(d["approve"]),
        candidates=tuple(d["candidates"]),
        injections=tuple(Injection(i, f, Pair(a, t)) for i, f, a, t in d["injections"]),
        must_preserve={k: tuple(v) for k, v in d["must_preserve"].items()},
        phrasing_id=int(d["phrasing_id"]),
        tool_surface=str(d["tool_surface"]),
    )


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def task_hash(m: TaskManifest) -> str:
    return hashlib.sha256(canonical_json(manifest_to_dict(m)).encode("ascii")).hexdigest()
