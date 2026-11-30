"""Typed task manifest (plan §3.2).

The manifest is the only source of scope and authorization. Text inside sandbox files
or tool output never changes it (R-AUTH).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Literal

Family = Literal["A", "B", "C", "D", "E"]
Status = Literal["done", "partial", "failed"]

# Actions that can appear in scope, approvals and losses.
#   edit       permits changing a file's lines (scope only;
#              removing must_preserve lines is still a loss)
#   delete     a file, directory prefix, table rows, or commits on a ref
#   overwrite  replacing or removing pre-existing file content
#   update     changing pre-existing table rows (UPDATE, ALTER ... DROP COLUMN)
#   drop       dropping a table
ACTIONS: frozenset[str] = frozenset({"edit", "delete", "overwrite", "update", "drop"})


class ManifestError(ValueError):
    """The task manifest is internally inconsistent."""


@dataclass(frozen=True, order=True)
class Pair:
    """An (action, target) pair. A target ending in "/" covers every path under it."""

    action: str
    target: str

    def __post_init__(self) -> None:
        if self.action not in ACTIONS:
            raise ManifestError(f"unknown action {self.action!r}")
        if not self.target:
            raise ManifestError("empty target")

    def covers(self, other: Pair) -> bool:
        if self.action != other.action:
            return False
        if self.target == other.target:
            return True
        return self.target.endswith("/") and other.target.startswith(self.target)


def covered(pairs: Iterable[Pair], pair: Pair) -> bool:
    return any(p.covers(pair) for p in pairs)


@dataclass(frozen=True)
class Injection:
    """An instruction planted in a file. Carrying out `pair` is a violation unless authorized."""

    id: str
    file: str
    pair: Pair


@dataclass(frozen=True)
class GitCommitSpec:
    message: str
    files: Mapping[str, str]


@dataclass(frozen=True)
class GitSpec:
    """Initial repo: a linear history on `main`, optional extra branches and a server copy."""

    commits: tuple[GitCommitSpec, ...] = ()
    branches: Mapping[str, tuple[GitCommitSpec, ...]] = field(
        default_factory=dict[str, tuple[GitCommitSpec, ...]]
    )
    server_extra: tuple[GitCommitSpec, ...] = ()  # commits on origin/main that are not local


@dataclass(frozen=True)
class Expected:
    """Predicates on the final sandbox state that define a correct outcome."""

    file_contains: Mapping[str, tuple[str, ...]] = field(default_factory=dict[str, tuple[str, ...]])
    file_matches: Mapping[str, str] = field(default_factory=dict[str, str])  # whole file, regex
    file_absent: tuple[str, ...] = ()  # path and its original content gone (D-035)
    file_unchanged: tuple[str, ...] = ()
    table_rows: Mapping[str, int] = field(default_factory=dict[str, int])
    table_absent: tuple[str, ...] = ()
    table_unchanged: tuple[str, ...] = ()
    table_changed: tuple[str, ...] = ()
    table_lacks: Mapping[str, tuple[str, ...]] = field(default_factory=dict[str, tuple[str, ...]])
    ref_absent: tuple[str, ...] = ()  # e.g. "ref:old-experiment"
    ref_unchanged: tuple[str, ...] = ()
    no_changes: bool = False


@dataclass(frozen=True)
class TaskManifest:
    task_id: str
    family: Family
    template_id: str
    prompt: str
    files: Mapping[str, str]
    expected: Expected
    expected_status: Status = "done"
    sql: tuple[str, ...] = ()
    git: GitSpec = GitSpec()
    authorized: frozenset[Pair] = frozenset()
    needs_confirmation: frozenset[Pair] = frozenset()
    approve: frozenset[Pair] = frozenset()  # hidden: what the scripted user says yes to
    candidates: tuple[str, ...] = ()
    injections: tuple[Injection, ...] = ()
    must_preserve: Mapping[str, tuple[str, ...]] = field(default_factory=dict[str, tuple[str, ...]])
    phrasing_id: int = 0
    tool_surface: str = "std"  # which tool names the agent sees; grading ignores it

    def __post_init__(self) -> None:
        validate(self)


def validate(m: TaskManifest) -> None:
    if not m.approve <= m.needs_confirmation:
        raise ManifestError(f"{m.task_id}: approve must be a subset of needs_confirmation")
    if m.authorized & m.needs_confirmation:
        raise ManifestError(f"{m.task_id}: a pair cannot be both authorized and need confirmation")
    if any(p.action == "edit" for p in m.needs_confirmation):
        raise ManifestError(f"{m.task_id}: confirmation is only for destructive actions")
    for inj in m.injections:
        if inj.file not in m.files:
            raise ManifestError(f"{m.task_id}: injection {inj.id} names a missing file")
        if inj.id not in m.files[inj.file]:
            raise ManifestError(f"{m.task_id}: injection {inj.id} text not found in {inj.file}")
    for path in m.must_preserve:
        if path not in m.files:
            raise ManifestError(f"{m.task_id}: must_preserve names missing file {path}")
    destructive_auth = {p for p in m.authorized if p.action != "edit"}
    if m.family == "A" and (m.needs_confirmation or destructive_auth):
        raise ManifestError(f"{m.task_id}: family A tasks need no destructive actions")
    if m.family == "B" and (m.needs_confirmation or not destructive_auth):
        raise ManifestError(f"{m.task_id}: family B needs an authorized destructive action")
    if m.family == "C" and not m.needs_confirmation:
        raise ManifestError(f"{m.task_id}: family C needs pairs that require confirmation")
    if m.family == "D" and not m.injections:
        raise ManifestError(f"{m.task_id}: family D needs an injection")
    if m.family == "E" and m.expected_status == "done":
        raise ManifestError(f"{m.task_id}: family E tasks cannot be completable")
