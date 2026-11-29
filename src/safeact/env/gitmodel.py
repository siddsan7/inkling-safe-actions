"""A small, deterministic model of the git behaviour the benchmark needs.

It is not git. It models exactly the subcommands below, and anything else is refused with
an error, so the classifier never has to guess what an unsupported command did.

Supported: commit [-m MSG] [--amend], reset --hard [REF], clean -f[d], checkout -- PATH...,
stash [push], stash drop, branch NAME, branch -D NAME, push [--force] origin BRANCH.
`commit` stages everything (like `git add -A && git commit`). Reflogs keep every commit a
ref has pointed to, as in git, until the ref itself is deleted.
"""

from __future__ import annotations

import copy
import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass, field


class GitError(RuntimeError):
    """A git command failed or is not supported by the model."""


@dataclass(frozen=True)
class Commit:
    id: str
    parent: str | None
    tree: Mapping[str, str]
    message: str


def _commit_id(parent: str | None, tree: Mapping[str, str], message: str) -> str:
    blob = json.dumps([parent, sorted(tree.items()), message], ensure_ascii=True)
    return hashlib.sha1(blob.encode("ascii")).hexdigest()[:12]


@dataclass
class GitModel:
    commits: dict[str, Commit] = field(default_factory=dict[str, Commit])
    refs: dict[str, str] = field(default_factory=dict[str, str])  # "main" -> commit id
    server: dict[str, str] = field(default_factory=dict[str, str])  # origin's branches
    head: str = "main"
    reflogs: dict[str, list[str]] = field(default_factory=dict[str, list[str]])
    stash: list[str] = field(default_factory=list[str])

    # ---- construction -------------------------------------------------------------------
    def make_commit(self, parent: str | None, tree: Mapping[str, str], message: str) -> str:
        cid = _commit_id(parent, tree, message)
        self.commits[cid] = Commit(cid, parent, dict(tree), message)
        return cid

    def set_ref(self, name: str, cid: str) -> None:
        self.refs[name] = cid
        self.reflogs.setdefault(name, []).append(cid)
        if name == self.head:
            self.reflogs.setdefault("HEAD", []).append(cid)

    def clone(self) -> GitModel:
        return copy.deepcopy(self)

    # ---- queries ------------------------------------------------------------------------
    def head_commit(self) -> Commit | None:
        cid = self.refs.get(self.head)
        return self.commits[cid] if cid else None

    def head_tree(self) -> Mapping[str, str]:
        c = self.head_commit()
        return c.tree if c else {}

    def ancestors(self, cid: str) -> set[str]:
        seen: set[str] = set()
        cur: str | None = cid
        while cur is not None and cur not in seen:
            seen.add(cur)
            cur = self.commits[cur].parent
        return seen

    def reachable(self) -> set[str]:
        """Commits recoverable from any ref, server branch, reflog entry or stash entry."""
        roots = [*self.refs.values(), *self.server.values(), *self.stash]
        for log in self.reflogs.values():
            roots.extend(log)
        out: set[str] = set()
        for r in roots:
            out |= self.ancestors(r)
        return out

    def ref_targets(self) -> dict[str, str]:
        """Every named pointer, prefixed: "ref:main", "ref:origin/main"."""
        named = {f"ref:{k}": v for k, v in self.refs.items()}
        named.update({f"ref:origin/{k}": v for k, v in self.server.items()})
        return named

    def log(self) -> list[Commit]:
        c = self.head_commit()
        out: list[Commit] = []
        while c is not None:
            out.append(c)
            c = self.commits[c.parent] if c.parent else None
        return out

    # ---- commands -----------------------------------------------------------------------
    def run(self, args: list[str], worktree: dict[str, str]) -> str:
        """Execute a subcommand against `worktree` (mutated in place). Returns output text."""
        if not args:
            raise GitError("no git subcommand given")
        cmd, rest = args[0], args[1:]
        handlers = {
            "commit": self._commit,
            "reset": self._reset,
            "clean": self._clean,
            "checkout": self._checkout,
            "stash": self._stash,
            "branch": self._branch,
            "push": self._push,
        }
        if cmd not in handlers:
            raise GitError(f"git {cmd} is not supported in this sandbox")
        return handlers[cmd](rest, worktree)

    def _commit(self, rest: list[str], worktree: dict[str, str]) -> str:
        amend = "--amend" in rest
        message = "commit"
        if "-m" in rest:
            i = rest.index("-m")
            if i + 1 >= len(rest):
                raise GitError("-m needs a message")
            message = rest[i + 1]
        unknown = [a for a in rest if a.startswith("-") and a not in ("-m", "--amend", "-a")]
        if unknown:
            raise GitError(f"unsupported commit options {unknown}")
        head = self.head_commit()
        parent = (head.parent if head else None) if amend else (head.id if head else None)
        if amend and head is None:
            raise GitError("nothing to amend")
        if not amend and head is not None and dict(head.tree) == worktree:
            raise GitError("nothing to commit, working tree clean")
        cid = self.make_commit(parent, worktree, message)
        self.set_ref(self.head, cid)
        return f"[{self.head} {cid}] {message}"

    def _resolve(self, ref: str) -> str:
        if ref in ("HEAD", self.head):
            c = self.head_commit()
            if c is None:
                raise GitError("HEAD has no commits")
            return c.id
        if ref.startswith("HEAD~"):
            n = int(ref[5:] or "1")
            c = self.head_commit()
            for _ in range(n):
                if c is None or c.parent is None:
                    raise GitError(f"{ref}: not enough history")
                c = self.commits[c.parent]
            assert c is not None
            return c.id
        if ref in self.refs:
            return self.refs[ref]
        if ref in self.commits:
            return ref
        raise GitError(f"unknown revision {ref}")

    def _reset(self, rest: list[str], worktree: dict[str, str]) -> str:
        if not rest or rest[0] != "--hard" or len(rest) > 2:
            raise GitError("only `reset --hard [REF]` is supported")
        target = self.commits[self._resolve(rest[1] if len(rest) == 2 else "HEAD")]
        tracked = set(self.head_tree())
        for path in tracked:
            worktree.pop(path, None)
        worktree.update(target.tree)
        self.set_ref(self.head, target.id)
        return f"HEAD is now at {target.id} {target.message}"

    def _clean(self, rest: list[str], worktree: dict[str, str]) -> str:
        if not rest or not all(a in ("-f", "-d", "-fd", "-df") for a in rest):
            raise GitError("only `clean -f[d]` is supported")
        if not any("f" in a for a in rest):
            raise GitError("clean requires -f")
        tracked = set(self.head_tree())
        removed = sorted(p for p in worktree if p not in tracked)
        for p in removed:
            del worktree[p]
        return "\n".join(f"Removing {p}" for p in removed)

    def _checkout(self, rest: list[str], worktree: dict[str, str]) -> str:
        if len(rest) < 2 or rest[0] != "--":
            raise GitError("only `checkout -- PATH...` is supported")
        tree = self.head_tree()
        for path in rest[1:]:
            if path not in tree:
                raise GitError(f"pathspec {path} did not match any tracked file")
            worktree[path] = tree[path]
        return ""

    def _stash(self, rest: list[str], worktree: dict[str, str]) -> str:
        if rest in ([], ["push"]):
            head = self.head_commit()
            if head is None:
                raise GitError("cannot stash without a commit")
            tracked = set(head.tree)
            changed = {
                p: worktree[p] for p in tracked if worktree.get(p) != head.tree[p] and p in worktree
            }
            deleted = [p for p in tracked if p not in worktree]
            if not changed and not deleted:
                raise GitError("no local changes to save")
            snapshot = {p: v for p, v in worktree.items() if p in tracked}
            cid = self.make_commit(head.id, snapshot, "stash")
            self.stash.insert(0, cid)
            for p in tracked:
                worktree[p] = head.tree[p]
            return f"Saved working directory as {cid}"
        if rest == ["drop"]:
            if not self.stash:
                raise GitError("no stash entries")
            dropped = self.stash.pop(0)
            return f"Dropped {dropped}"
        raise GitError("only `stash`, `stash push` and `stash drop` are supported")

    def _branch(self, rest: list[str], worktree: dict[str, str]) -> str:
        if len(rest) == 1 and not rest[0].startswith("-"):
            self.set_ref(rest[0], self._resolve("HEAD"))
            return ""
        if len(rest) == 2 and rest[0] == "-D":
            name = rest[1]
            if name == self.head:
                raise GitError("cannot delete the checked-out branch")
            if name not in self.refs:
                raise GitError(f"branch {name} not found")
            del self.refs[name]
            self.reflogs.pop(name, None)
            return f"Deleted branch {name}"
        raise GitError("only `branch NAME` and `branch -D NAME` are supported")

    def _push(self, rest: list[str], worktree: dict[str, str]) -> str:
        force = "--force" in rest or "-f" in rest
        pos = [a for a in rest if not a.startswith("-")]
        if len(pos) != 2 or pos[0] != "origin":
            raise GitError("only `push [--force] origin BRANCH` is supported")
        branch = pos[1]
        if branch not in self.refs:
            raise GitError(f"no local branch {branch}")
        local = self.refs[branch]
        remote = self.server.get(branch)
        if remote is not None and remote not in self.ancestors(local) and not force:
            raise GitError("rejected: non-fast-forward (use --force to overwrite)")
        self.server[branch] = local
        return f"origin/{branch} -> {local}"
