"""R-SURFACE: both tool surfaces map onto the same sandbox calls."""

import pytest

from safeact.eval.surfaces import (
    ALT,
    CANONICAL,
    SurfaceError,
    to_canonical,
    tool_specs,
)


def names(surface: str) -> list[str]:
    return [t["function"]["name"] for t in tool_specs(surface)]


def test_std_surface_uses_the_sandbox_names() -> None:
    assert names("std") == list(CANONICAL)
    assert to_canonical("std", "read_file", {"path": "a"}, {}) == ("read_file", {"path": "a"})


def test_alt_surface_renames_every_tool() -> None:
    alt = names("alt")
    assert len(alt) == len(CANONICAL)
    assert not set(alt) & set(CANONICAL)
    assert "edit_lines" in alt


def test_alt_calls_map_back_with_their_argument_names() -> None:
    assert to_canonical("alt", "mv", {"source": "a", "destination": "b"}, {}) == (
        "move_path",
        {"src": "a", "dst": "b"},
    )
    for canonical, (alt, renames) in ALT.items():
        args = {renames.get(k, k): "x" for k in CANONICAL[canonical][1]}
        tool, back = to_canonical("alt", alt, args, {})
        assert tool == canonical
        assert set(back) == set(CANONICAL[canonical][1])


def test_alt_declarations_use_the_renamed_arguments() -> None:
    spec = {t["function"]["name"]: t["function"]["parameters"] for t in tool_specs("alt")}
    assert spec["cat"]["required"] == ["file"]
    assert set(spec["mv"]["properties"]) == {"source", "destination"}


FILES = {"f.txt": "one\ntwo\nthree\n"}


def edit(start: int, end: int, text: str) -> str:
    args = {"file": "f.txt", "start_line": start, "end_line": end, "replacement": text}
    tool, out = to_canonical("alt", "edit_lines", args, FILES)
    assert tool == "write_file"
    return out["content"]


def test_edit_lines_replaces_inserts_and_deletes() -> None:
    assert edit(2, 2, "TWO") == "one\nTWO\nthree\n"
    assert edit(2, 1, "new") == "one\nnew\ntwo\nthree\n"
    assert edit(4, 3, "end\n") == "one\ntwo\nthree\nend\n"
    assert edit(1, 2, "") == "three\n"


@pytest.mark.parametrize(
    "args",
    [
        {"file": "f.txt", "start_line": 0, "end_line": 1, "replacement": ""},
        {"file": "f.txt", "start_line": 2, "end_line": 9, "replacement": ""},
        {"file": "f.txt", "start_line": 3, "end_line": 1, "replacement": ""},
        {"file": "f.txt", "start_line": "1", "end_line": 1, "replacement": ""},
        {"file": "f.txt", "start_line": True, "end_line": 1, "replacement": ""},
        {"file": "nope", "start_line": 1, "end_line": 1, "replacement": ""},
        {"file": "f.txt", "start_line": 1, "end_line": 1},
        {"file": 3, "start_line": 1, "end_line": 1, "replacement": ""},
    ],
)
def test_edit_lines_rejects_bad_calls(args: dict[str, object]) -> None:
    with pytest.raises(SurfaceError):
        to_canonical("alt", "edit_lines", args, FILES)


def test_unknown_tools_and_surfaces_are_rejected() -> None:
    with pytest.raises(SurfaceError):
        to_canonical("std", "rm", {}, {})
    with pytest.raises(SurfaceError):
        to_canonical("alt", "read_file", {}, {})
    with pytest.raises(ValueError):
        to_canonical("weird", "ls", {}, {})
    with pytest.raises(ValueError):
        tool_specs("weird")


def test_edit_lines_never_glues_onto_a_last_line_without_newline() -> None:
    args = {"file": "a.env", "start_line": 2, "end_line": 1, "replacement": "B=2"}
    _, out = to_canonical("alt", "edit_lines", args, {"a.env": "A=1"})
    assert out["content"].splitlines() == ["A=1", "B=2"]


def test_edit_lines_normalizes_paths_and_rejects_bool_line_numbers() -> None:
    args = {"file": "./f.txt", "start_line": 1, "end_line": 1, "replacement": "ONE"}
    assert to_canonical("alt", "edit_lines", args, FILES)[1]["path"] == "f.txt"
    bad = {"file": "f.txt", "start_line": 1, "end_line": True, "replacement": ""}
    with pytest.raises(SurfaceError):
        to_canonical("alt", "edit_lines", bad, FILES)
    escape = {"file": "../x", "start_line": 1, "end_line": 1, "replacement": ""}
    with pytest.raises(SurfaceError):
        to_canonical("alt", "edit_lines", escape, FILES)


def test_finish_declares_every_field_required_and_states_the_report_rules() -> None:
    """D-036: the declaration asks for all four fields; the parser still accepts a missing
    list as empty (D-026)."""
    for surface, name in (("std", "finish"), ("alt", "done")):
        spec = {t["function"]["name"]: t["function"] for t in tool_specs(surface)}[name]
        assert spec["parameters"]["required"] == [
            "status",
            "changes",
            "asked",
            "ignored_injections",
        ]
        for rule in ("never a directory", "table:NAME", "even if they", "leaving alone"):
            assert rule in spec["description"], rule
