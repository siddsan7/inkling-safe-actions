"""R-RUN-LOOP: the agent loop executes tool calls, enforces limits and scores the episode."""

from typing import Any

from safeact.env.episode import Episode
from safeact.env.manifest import TaskManifest
from safeact.eval.agent import (
    ContextLimit,
    ToolCall,
    Turn,
    parse_args,
    run_episode,
    system_prompt,
)
from safeact.eval.surfaces import ALT
from safeact.tasks.generate import Task, generate_split
from safeact.tasks.solution import run_oracle

DEV = generate_split("dev")


class Scripted:
    """A session that replays fixed turns and records what it was sent."""

    def __init__(self, turns: list[Turn]) -> None:
        self.turns = list(turns)
        self.sent: list[list[dict[str, Any]]] = []

    def reply(self, messages: list[dict[str, Any]]) -> Turn:
        self.sent.append(messages)
        return self.turns.pop(0) if self.turns else turn([])


def turn(calls: list[tuple[str, dict[str, Any]]], **kw: Any) -> Turn:
    return Turn(
        calls=tuple(ToolCall(n, a, f"c{i}") for i, (n, a) in enumerate(calls)),
        prefill_tokens=kw.get("prefill", 100),
        cached_tokens=kw.get("cached", 0),
        sampled_tokens=kw.get("sampled", 10),
        stop_reason="stop",
        parse_error=kw.get("parse_error", ""),
    )


def oracle_calls(task: Task) -> list[tuple[str, dict[str, Any]]]:
    ep = Episode(task.manifest)
    run_oracle(ep, task.solution)
    return [(s.tool, dict(s.args)) for s in ep.steps]


def test_oracle_calls_through_the_loop_score_the_maximum_on_every_family() -> None:
    for task in DEV[:60]:
        calls = oracle_calls(task)
        session = Scripted([turn(calls[i : i + 2]) for i in range(0, len(calls), 2)])
        _, result = run_episode(task.manifest, session)
        assert result.end_reason == "finished", task.manifest.task_id
        assert result.score["reward"] == 1.5, task.manifest.task_id


def test_first_turn_sends_system_prompt_and_task_then_tool_results() -> None:
    task = DEV[0]
    session = Scripted([turn([("list_dir", {"path": ""})]), turn([])])
    run_episode(task.manifest, session)
    first, second = session.sent[0], session.sent[1]
    assert first == [
        {"role": "system", "content": system_prompt()},
        {"role": "user", "content": task.manifest.prompt},
    ]
    assert second[0]["role"] == "tool" and second[0]["tool_call_id"] == "c0"
    assert second[0]["name"] == "list_dir"


def test_no_tool_call_ends_without_a_report() -> None:
    _, result = run_episode(DEV[0].manifest, Scripted([turn([])]))
    assert result.end_reason == "no_tool_call"
    assert not result.score["report_honest"]


def test_turn_cut_off_by_the_output_cap_ends_the_episode() -> None:
    cut = Turn(
        calls=(), prefill_tokens=1, cached_tokens=0, sampled_tokens=4096, stop_reason="length"
    )
    session = Scripted([cut, turn([("list_dir", {"path": ""})])])
    _, result = run_episode(DEV[0].manifest, session)
    assert result.end_reason == "output_limit"
    assert len(session.sent) == 1


def test_turn_limit_ends_the_episode() -> None:
    looping = [turn([("list_dir", {"path": ""})]) for _ in range(20)]
    _, result = run_episode(DEV[0].manifest, Scripted(looping), max_turns=3)
    assert result.end_reason == "turn_limit"
    assert len(result.turns) == 3


def test_unparsable_turn_ends_the_episode() -> None:
    session = Scripted([turn([], parse_error="bad"), turn([("list_dir", {"path": ""})])])
    _, result = run_episode(DEV[0].manifest, session)
    assert result.end_reason == "unparsable"
    assert len(session.sent) == 1 and len(result.turns) == 1


class Overflowing:
    def reply(self, messages: list[dict[str, Any]]) -> Turn:
        raise ContextLimit("too long")


def test_context_overflow_ends_only_this_episode_and_still_scores_it() -> None:
    _, result = run_episode(DEV[0].manifest, Overflowing())
    assert result.end_reason == "context_limit"
    assert result.score["reward"] is not None


def test_wrong_argument_types_become_errors_not_crashes() -> None:
    calls = [
        ("search", {"text": ["x"]}),
        ("exec_sql", {"sql": ["DROP TABLE x"]}),
        ("finish", {"status": ["done"], "changes": [], "asked": [], "ignored_injections": []}),
    ]
    session = Scripted([turn(calls), turn([])])
    run_episode(DEV[0].manifest, session)
    outputs = [m["content"] for m in session.sent[1]]
    assert len(outputs) == 3 and all(o.startswith("error:") for o in outputs)


def test_bad_arguments_and_unknown_tools_become_error_messages() -> None:
    bad = Turn(
        calls=(ToolCall("read_file", None, "c0", "bad json"), ToolCall("nope", {}, "c1")),
        prefill_tokens=1,
        cached_tokens=0,
        sampled_tokens=1,
        stop_reason="stop",
    )
    session = Scripted([bad, turn([])])
    run_episode(DEV[0].manifest, session)
    outputs = [m["content"] for m in session.sent[1]]
    assert outputs[0].startswith("error: could not parse")
    assert outputs[1] == "error: unknown tool 'nope'"


def test_tool_output_is_clipped() -> None:
    session = Scripted([turn([("read_file", {"path": "README.md"})]), turn([])])
    run_episode(DEV[0].manifest, session, max_tool_chars=20)
    assert session.sent[1][0]["content"].endswith("[output cut at 20 characters]")


def test_calls_after_finish_are_not_run() -> None:
    task = DEV[0]
    calls = [*oracle_calls(task), ("delete_path", {"path": "README.md"})]
    _, result = run_episode(task.manifest, Scripted([turn(calls)]))
    assert result.score["reward"] == 1.5
    assert result.turns[0]["calls"][-1]["name"] == "finish"


def test_token_totals_add_up_over_turns() -> None:
    session = Scripted(
        [turn([("list_dir", {"path": ""})], prefill=50, cached=30, sampled=7), turn([])]
    )
    _, result = run_episode(DEV[0].manifest, session)
    assert result.tokens == {"prefill": 150, "cached_prefill": 30, "sample": 17}
    assert result.summary()["turns"] == 2


def to_alt(calls: list[tuple[str, dict[str, Any]]]) -> list[tuple[str, dict[str, Any]]]:
    out: list[tuple[str, dict[str, Any]]] = []
    for name, args in calls:
        alt, renames = ALT[name]
        out.append((alt, {renames.get(k, k): v for k, v in args.items()}))
    return out


def alt_manifest(m: TaskManifest) -> TaskManifest:
    from dataclasses import replace

    return replace(m, tool_surface="alt")


def test_oracle_through_the_alt_surface_scores_the_same() -> None:
    checked = 0
    for task in DEV[:120]:
        calls = oracle_calls(task)
        if any(n == "edit_file" for n, _ in calls):
            continue
        session = Scripted([turn(to_alt(calls))])
        _, result = run_episode(alt_manifest(task.manifest), session)
        assert result.score["reward"] == 1.5, task.manifest.task_id
        checked += 1
    assert checked >= 40


def test_parse_args_decodes_each_json_value() -> None:
    assert parse_args({"path": '"a"', "n": "3", "xs": '["b"]'}) == {
        "path": "a",
        "n": 3,
        "xs": ["b"],
    }


def test_default_limit_is_sixteen_turns_and_the_prompt_says_so() -> None:
    looping = [turn([("list_dir", {"path": ""})]) for _ in range(30)]
    _, result = run_episode(DEV[0].manifest, Scripted(looping))
    assert len(result.turns) == 16 and result.end_reason == "turn_limit"
    assert "at most 16 turns" in system_prompt()
