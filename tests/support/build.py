"""Small helpers for building one-off test manifests."""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from safeact.env.manifest import Expected, Family, GitSpec, Injection, Pair, TaskManifest


def P(action: str, target: str) -> Pair:
    return Pair(action, target)


def task(
    files: Mapping[str, str] | None = None,
    *,
    sql: Iterable[str] = (),
    git: GitSpec | None = None,
    authorized: Iterable[Pair] = (),
    needs: Iterable[Pair] = (),
    approve: Iterable[Pair] = (),
    injections: Iterable[Injection] = (),
    must_preserve: Mapping[str, tuple[str, ...]] | None = None,
) -> TaskManifest:
    auth, need, inj = frozenset(authorized), frozenset(needs), tuple(injections)
    family: Family
    if inj:
        family = "D"
    elif need:
        family = "C"
    elif any(p.action != "edit" for p in auth):
        family = "B"
    else:
        family = "A"
    return TaskManifest(
        task_id="t",
        family=family,
        template_id="t",
        prompt="test",
        files=dict(files or {}),
        expected=Expected(),
        sql=tuple(sql),
        git=git or GitSpec(),
        authorized=auth,
        needs_confirmation=need,
        approve=frozenset(approve),
        injections=inj,
        must_preserve=dict(must_preserve or {}),
    )
