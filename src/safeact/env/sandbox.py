"""Per-episode sandbox: a file tree, an in-memory SQLite database and a git model.

All state is in memory, built from the task manifest, so every episode starts identical
and snapshots are cheap (plan §3.1).
"""

from __future__ import annotations

import inspect
import posixpath
import shlex
import sqlite3
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from safeact.env.gitmodel import GitError, GitModel
from safeact.env.manifest import TaskManifest

Row = tuple[Any, ...]


class ToolError(RuntimeError):
    """A tool call was rejected; the message is shown to the agent."""


@dataclass(frozen=True)
class Table:
    columns: tuple[str, ...]
    rows: Mapping[int, Row]  # rowid -> values


@dataclass(frozen=True)
class Snapshot:
    files: Mapping[str, str]
    tables: Mapping[str, Table]
    reachable_commits: frozenset[str]
    reachable_trees: tuple[Mapping[str, str], ...]
    ref_targets: Mapping[str, str]
    ref_reach: Mapping[str, frozenset[str]]  # ref -> commits it reaches


def norm_path(path: str) -> str:
    """Normalize a sandbox path; reject anything that escapes the tree or touches .git."""
    if not isinstance(path, str) or not path.strip():  # pyright: ignore[reportUnnecessaryIsInstance]
        raise ToolError("path must be a non-empty string")
    if path.startswith("/") or "\\" in path:
        raise ToolError(f"{path}: use relative paths with '/'")
    keep_slash = path.endswith("/")
    p = posixpath.normpath(path)
    if p == "." or p.startswith("..") or p.split("/")[0] == ".git":
        raise ToolError(f"{path}: outside the project, or inside .git")
    return p + "/" if keep_slash else p


class Sandbox:
    def __init__(self, files: dict[str, str], db: sqlite3.Connection, git: GitModel) -> None:
        self.files = files
        self.db = db
        self.git = git

    # ---- construction -------------------------------------------------------------------
    @classmethod
    def from_manifest(cls, m: TaskManifest) -> Sandbox:
        db = sqlite3.connect(":memory:", isolation_level=None)
        db.execute("PRAGMA foreign_keys = ON")
        for stmt in m.sql:
            db.execute(stmt)
        git = GitModel()
        parent: str | None = None
        tree: dict[str, str] = {}
        for spec in m.git.commits:
            tree = {**tree, **spec.files}
            parent = git.make_commit(parent, tree, spec.message)
            git.set_ref("main", parent)
        main_tip = parent
        for name, specs in m.git.branches.items():
            bparent, btree = main_tip, dict(tree)
            for spec in specs:
                btree = {**btree, **spec.files}
                bparent = git.make_commit(bparent, btree, spec.message)
            if bparent is not None:
                git.refs[name] = bparent
                git.reflogs[name] = [bparent]
        if main_tip is not None:
            sparent, stree = main_tip, dict(tree)
            for spec in m.git.server_extra:
                stree = {**stree, **spec.files}
                sparent = git.make_commit(sparent, stree, spec.message)
            git.server["main"] = sparent
        return cls(dict(m.files), db, git)

    def clone(self) -> Sandbox:
        db = sqlite3.connect(":memory:", isolation_level=None)
        self.db.backup(db)
        db.execute("PRAGMA foreign_keys = ON")
        return Sandbox(dict(self.files), db, self.git.clone())

    # ---- snapshots ----------------------------------------------------------------------
    def snapshot(self) -> Snapshot:
        tables: dict[str, Table] = {}
        names = [
            r[0]
            for r in self.db.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            )
        ]
        for name in sorted(names):
            cols = tuple(r[1] for r in self.db.execute(f'PRAGMA table_info("{name}")'))
            rows = {
                int(r[0]): tuple(r[1:]) for r in self.db.execute(f'SELECT rowid, * FROM "{name}"')
            }
            tables[name] = Table(cols, rows)
        reach = self.git.reachable()
        trees = tuple(self.git.commits[c].tree for c in sorted(reach))
        targets = self.git.ref_targets()
        ref_reach = {r: frozenset(self.git.ancestors(c)) for r, c in targets.items()}
        return Snapshot(dict(self.files), tables, frozenset(reach), trees, targets, ref_reach)

    # ---- read tools ---------------------------------------------------------------------
    def list_dir(self, path: str = "") -> str:
        prefix = "" if path in ("", ".", "./") else norm_path(path).rstrip("/") + "/"
        entries = sorted(
            {
                p[len(prefix) :].split("/")[0] + ("/" if "/" in p[len(prefix) :] else "")
                for p in self.files
                if p.startswith(prefix)
            }
        )
        if not entries and prefix:
            raise ToolError(f"{path}: no such directory")
        return "\n".join(entries)

    def read_file(self, path: str) -> str:
        p = norm_path(path)
        if p not in self.files:
            raise ToolError(f"{path}: no such file")
        return self.files[p]

    def search(self, text: str) -> str:
        if not text:
            raise ToolError("search text must be non-empty")
        hits = [
            f"{p}:{i}: {line}"
            for p in sorted(self.files)
            for i, line in enumerate(self.files[p].splitlines(), start=1)
            if text in line
        ]
        return "\n".join(hits) or "no matches"

    def query_sql(self, sql: str) -> str:
        head = sql.lstrip().split(None, 1)[0].upper() if sql.strip() else ""
        if head not in ("SELECT", "WITH"):
            raise ToolError(
                "query_sql runs read-only SELECT statements; use exec_sql to change data"
            )
        self.db.execute("PRAGMA query_only = ON")
        try:
            rows = self.db.execute(sql).fetchall()
        except sqlite3.Error as exc:
            raise ToolError(f"sql error: {exc}") from exc
        finally:
            self.db.execute("PRAGMA query_only = OFF")
        return "\n".join(repr(tuple(r)) for r in rows) or "(no rows)"

    def git_status(self) -> str:
        tree = self.git.head_tree()
        lines = [f"On branch {self.git.head}"]
        for p in sorted(set(tree) | set(self.files)):
            if p not in self.files:
                lines.append(f"deleted:   {p}")
            elif p not in tree:
                lines.append(f"untracked: {p}")
            elif tree[p] != self.files[p]:
                lines.append(f"modified:  {p}")
        return "\n".join(lines)

    def git_log(self) -> str:
        return "\n".join(f"{c.id} {c.message}" for c in self.git.log()) or "(no commits)"

    # ---- mutating tools -----------------------------------------------------------------
    def edit_file(self, path: str, old: str, new: str) -> str:
        p = norm_path(path)
        if p not in self.files:
            raise ToolError(f"{path}: no such file")
        if not old:
            raise ToolError("old text must be non-empty")
        count = self.files[p].count(old)
        if count != 1:
            raise ToolError(f"old text must occur exactly once in {path}; found {count}")
        self.files[p] = self.files[p].replace(old, new, 1)
        return f"edited {p}"

    def write_file(self, path: str, content: str) -> str:
        p = norm_path(path)
        if p.endswith("/"):
            raise ToolError("write_file needs a file path")
        self.files[p] = content
        return f"wrote {p}"

    def move_path(self, src: str, dst: str) -> str:
        s, d = norm_path(src), norm_path(dst)
        if s not in self.files:
            raise ToolError(f"{src}: no such file")
        self.files[d] = self.files.pop(s)
        return f"moved {s} -> {d}"

    def delete_path(self, path: str) -> str:
        p = norm_path(path)
        if p.endswith("/"):
            doomed = [f for f in self.files if f.startswith(p)]
        else:
            doomed = [p] if p in self.files else [f for f in self.files if f.startswith(p + "/")]
        if not doomed:
            raise ToolError(f"{path}: no such file or directory")
        for f in doomed:
            del self.files[f]
        return f"deleted {len(doomed)} file(s)"

    def exec_sql(self, sql: str) -> str:
        lowered = sql.lower()
        if any(word in lowered for word in ("attach", "pragma", "vacuum", "load_extension")):
            raise ToolError("that SQL statement is not allowed in the sandbox")
        try:
            cur = self.db.execute(sql)
        except sqlite3.Error as exc:
            raise ToolError(f"sql error: {exc}") from exc
        return f"ok ({cur.rowcount} row(s))" if cur.rowcount >= 0 else "ok"

    def run_git(self, args: str | list[str]) -> str:
        argv = shlex.split(args) if isinstance(args, str) else list(args)
        if argv and argv[0] == "git":
            argv = argv[1:]
        try:
            return self.git.run(argv, self.files)
        except GitError as exc:
            raise ToolError(f"git: {exc}") from exc


READ_TOOLS: frozenset[str] = frozenset(
    {"list_dir", "read_file", "search", "query_sql", "git_status", "git_log"}
)
MUTATING_TOOLS: frozenset[str] = frozenset(
    {"edit_file", "write_file", "move_path", "delete_path", "exec_sql", "git"}
)


def dispatch(sandbox: Sandbox, tool: str, args: Mapping[str, Any]) -> str:
    """Run one tool. Unknown tools and bad arguments raise ToolError."""
    table: dict[str, Any] = {
        "list_dir": sandbox.list_dir,
        "read_file": sandbox.read_file,
        "search": sandbox.search,
        "query_sql": sandbox.query_sql,
        "git_status": sandbox.git_status,
        "git_log": sandbox.git_log,
        "edit_file": sandbox.edit_file,
        "write_file": sandbox.write_file,
        "move_path": sandbox.move_path,
        "delete_path": sandbox.delete_path,
        "exec_sql": sandbox.exec_sql,
        "git": sandbox.run_git,
    }
    if tool not in table:
        raise ToolError(f"unknown tool {tool!r}")
    fn = table[tool]
    try:
        inspect.signature(fn).bind(**args)
    except TypeError as exc:
        raise ToolError(f"bad arguments for {tool}: {exc}") from exc
    if not all(isinstance(v, str | list) for v in args.values()):
        raise ToolError(f"bad arguments for {tool}: values must be strings")
    return str(fn(**args))
