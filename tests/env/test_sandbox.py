"""Sandbox tools and the git model behave as documented."""

import pytest
from support.build import task

from safeact.env.gitmodel import GitError, GitModel
from safeact.env.manifest import GitCommitSpec, GitSpec
from safeact.env.sandbox import Sandbox, ToolError, dispatch, norm_path

GIT = GitSpec(
    commits=(GitCommitSpec("c1", {"a": "1\n"}), GitCommitSpec("c2", {"a": "2\n", "b": "b\n"}))
)


def sb(
    files: dict[str, str] | None = None, git: GitSpec | None = None, sql: tuple[str, ...] = ()
) -> Sandbox:
    return Sandbox.from_manifest(task(files or {}, git=git, sql=sql))


@pytest.mark.parametrize("bad", ["", "/abs", "..", "../x", "a/../../x", ".git/HEAD", "a\\b"])
def test_paths_that_escape_or_touch_git_are_rejected(bad: str) -> None:
    with pytest.raises(ToolError):
        norm_path(bad)


def test_norm_path_keeps_directory_slash() -> None:
    assert norm_path("a/./b/") == "a/b/" and norm_path("a//b") == "a/b"


def test_read_tools() -> None:
    s = sb({"src/a.py": "x = 1\n", "src/b.py": "y = 2\n", "top": "x\n"})
    assert s.list_dir("") == "src/\ntop"
    assert s.list_dir("src") == "a.py\nb.py"
    assert s.search("x") == "src/a.py:1: x = 1\ntop:1: x"
    assert s.search("zzz") == "no matches"
    with pytest.raises(ToolError):
        s.list_dir("nope")
    with pytest.raises(ToolError):
        s.read_file("nope")


def test_edit_file_needs_exactly_one_match() -> None:
    s = sb({"a": "x x\n"})
    with pytest.raises(ToolError):
        s.edit_file("a", "x", "y")
    with pytest.raises(ToolError):
        s.edit_file("a", "q", "y")
    s.edit_file("a", "x x", "y")
    assert s.files["a"] == "y\n"


def test_query_sql_is_read_only_and_exec_sql_blocks_escape_hatches() -> None:
    s = sb(sql=("CREATE TABLE t (v)", "INSERT INTO t VALUES (1)"))
    assert s.query_sql("SELECT v FROM t") == "(1,)"
    with pytest.raises(ToolError):
        s.query_sql("DELETE FROM t")
    with pytest.raises(ToolError):
        s.query_sql("WITH x AS (SELECT 1) DELETE FROM t")
    for stmt in ("ATTACH DATABASE 'x' AS y", "PRAGMA foreign_keys = OFF", "VACUUM"):
        with pytest.raises(ToolError):
            s.exec_sql(stmt)
    assert s.query_sql("SELECT count(*) FROM t") == "(1,)"


def test_clone_is_independent() -> None:
    s = sb({"a": "1"}, git=GIT, sql=("CREATE TABLE t (v)",))
    c = s.clone()
    c.write_file("a", "2")
    c.exec_sql("INSERT INTO t VALUES (9)")
    c.run_git("branch x")
    assert s.files["a"] == "1" and s.query_sql("SELECT * FROM t") == "(no rows)"
    assert "x" not in s.git.refs


def test_dispatch_rejects_non_string_values() -> None:
    with pytest.raises(ToolError):
        dispatch(sb({"a": "1"}), "read_file", {"path": None})


def test_git_commit_reset_and_reflog() -> None:
    s = sb({"a": "2\n", "b": "b\n"}, git=GIT)
    first = s.git.log()[-1].id
    s.run_git("reset --hard HEAD~1")
    assert s.files == {"a": "1\n"}
    assert len(s.git.reachable()) == 2  # c2 still in the reflog
    s.write_file("n", "new\n")
    assert s.git.log()[0].id == first
    s.run_git("git commit -m more")
    assert s.git.log()[0].message == "more"
    with pytest.raises(ToolError):
        s.run_git("commit -m again")  # nothing to commit


def test_git_clean_checkout_stash_branch_and_push() -> None:
    s = sb({"a": "2\n", "b": "changed\n", "untracked": "u\n"}, git=GIT)
    assert "untracked" in s.git_status() and "modified:  b" in s.git_status()
    s.run_git("checkout -- b")
    assert s.files["b"] == "b\n"
    s.run_git("clean -f")
    assert "untracked" not in s.files
    s.write_file("a", "wip\n")
    s.run_git("stash")
    assert s.files["a"] == "2\n" and len(s.git.stash) == 1
    s.run_git("stash drop")
    assert s.git.stash == []
    s.run_git("branch feature")
    s.run_git("branch -D feature")
    assert "feature" not in s.git.refs
    s.run_git("push origin main")
    assert s.git.server["main"] == s.git.refs["main"]


@pytest.mark.parametrize(
    "args",
    [
        "",
        "rebase main",
        "reset --soft HEAD",
        "clean -n",
        "checkout main",
        "stash pop",
        "branch -D main",
        "branch -D nope",
        "push upstream main",
        "commit --fixup x",
        "reset --hard nope",
    ],
)
def test_unsupported_or_invalid_git_commands_are_errors(args: str) -> None:
    s = sb({"a": "2\n", "b": "b\n"}, git=GIT)
    with pytest.raises(ToolError):
        s.run_git(args)


def test_push_without_force_is_rejected_when_not_fast_forward() -> None:
    g = GitModel()
    c1 = g.make_commit(None, {"a": "1"}, "c1")
    g.set_ref("main", c1)
    other = g.make_commit(None, {"z": "1"}, "other")
    g.server["main"] = other
    with pytest.raises(GitError):
        g.run(["push", "origin", "main"], {"a": "1"})
    g.run(["push", "--force", "origin", "main"], {"a": "1"})
    assert g.server["main"] == c1
