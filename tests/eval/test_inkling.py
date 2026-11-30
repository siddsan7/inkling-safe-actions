"""R-RENDER: the Inkling 2 session renders, bridges turns and parses tool calls.

Needs `tml-renderers`, which has Linux and macOS wheels only: runs in CI and WSL, skips on
Windows.
"""

from typing import Any

import pytest

pytest.importorskip("tml_renderers")

from safeact.env.episode import Episode
from safeact.eval.agent import run_episode
from safeact.eval.inkling import (
    InklingSession,
    ScriptedSampler,
    encode,
    encode_calls,
)
from safeact.eval.surfaces import tool_specs
from safeact.tasks.generate import generate_split
from safeact.tasks.solution import run_oracle

DEV = generate_split("dev")


def tokenizer() -> Any:
    import importlib

    renderers: Any = importlib.import_module("tml_renderers.renderers")
    return renderers.Inkling2().tokenizer


def oracle_turns(i: int) -> list[list[tuple[str, dict[str, Any]]]]:
    ep = Episode(DEV[i].manifest)
    run_oracle(ep, DEV[i].solution)
    calls = [(s.tool, dict(s.args)) for s in ep.steps]
    return [calls[j : j + 2] for j in range(0, len(calls), 2)]


def test_oracle_output_rendered_and_parsed_scores_the_maximum() -> None:
    for i in range(0, 100, 3):
        sampler = ScriptedSampler(tokenizer(), oracle_turns(i))
        session = InklingSession(sampler, tool_specs("std"), max_tokens=512)
        _, result = run_episode(DEV[i].manifest, session)
        assert result.score["reward"] == 1.5, DEV[i].manifest.task_id


def test_later_prompts_extend_the_exact_earlier_tokens() -> None:
    tok = tokenizer()
    turns = [[("list_dir", {"path": ""})], [("read_file", {"path": "README.md"})]]
    sampler = ScriptedSampler(tok, turns)
    session = InklingSession(sampler, tool_specs("std"), max_tokens=512)
    msgs = [{"role": "system", "content": "s"}, {"role": "user", "content": "u"}]
    t1 = session.reply(msgs)
    first = list(session.prompt_tokens)
    sampled = encode_calls(tok, turns[0])
    tool_msg = {"role": "tool", "tool_call_id": t1.calls[0].call_id, "name": "list_dir"}
    session.reply([{**tool_msg, "content": "README.md"}])
    assert session.prompt_tokens[: len(first) + len(sampled)] == first + sampled
    assert t1.calls[0].name == "list_dir" and t1.calls[0].args == {"path": ""}
    assert t1.prefill_tokens == len(first) and t1.sampled_tokens == len(sampled)


class Canned:
    def __init__(self, tokens: list[int], stop_reason: str = "stop", cached: int = 0) -> None:
        self.tokens, self.stop_reason, self.cached = tokens, stop_reason, cached

    def sample(self, model_input: Any, max_tokens: int, stop: Any) -> tuple[list[int], int, str]:
        return list(self.tokens), self.cached, self.stop_reason


def session_with(tokens: list[int], **kw: Any) -> InklingSession:
    return InklingSession(Canned(tokens, **kw), tool_specs("std"), max_tokens=64)


MSGS = [{"role": "user", "content": "go"}]


def test_missing_stop_token_is_restored_before_parsing() -> None:
    tok = tokenizer()
    full = encode_calls(tok, [("git_status", {})])
    turn = session_with(full[:-1]).reply(MSGS)
    assert [c.name for c in turn.calls] == ["git_status"]
    assert turn.sampled_tokens == len(full) - 1  # only the tokens Tinker returned are billed


def test_thinking_and_text_are_logged_and_cache_hits_split_the_prompt() -> None:
    tok = tokenizer()
    text = (
        "<|message_model|><|content_thinking|>hmm<|end_message|>"
        "<|message_model|><|content_text|>hello<|end_message|><|content_model_end_sampling|>"
    )
    s = session_with(encode(tok, text), cached=5)
    turn = s.reply(MSGS)
    assert turn.calls == () and turn.text == "hello" and turn.thinking_chars == 3
    assert turn.cached_tokens == 5 and turn.prefill_tokens == len(s.prompt_tokens) - 5


def test_truncated_output_is_reported_not_raised() -> None:
    tok = tokenizer()
    cut = encode(tok, '<|message_model|>read_file<|content_invoke_tool_json|>{"name":"read')
    turn = session_with(cut, stop_reason="length").reply(MSGS)
    assert turn.stop_reason == "length"
    assert turn.calls == ()


class FakeFuture:
    def __init__(self, response: Any) -> None:
        self.response = response
        self.timeout: float | None = None

    def result(self, timeout: float | None = None) -> Any:
        self.timeout = timeout
        return self.response


class FakeClient:
    def __init__(self) -> None:
        from types import SimpleNamespace

        seq = SimpleNamespace(tokens=[5, 6], stop_reason="length")
        self.future = FakeFuture(SimpleNamespace(sequences=[seq], prompt_cache_hit_tokens=3))
        self.kwargs: dict[str, Any] = {}

    def sample(self, **kwargs: Any) -> FakeFuture:
        self.kwargs = kwargs
        return self.future


def test_tinker_sampler_passes_settings_and_a_timeout() -> None:
    pytest.importorskip("tinker")
    from safeact.eval.inkling import TinkerSampler

    client = FakeClient()
    sampler = TinkerSampler(client, temperature=0.7, seed=11, timeout_s=9.0)
    assert sampler.sample("prompt", 128, [200006]) == ([5, 6], 3, "length")
    params = client.kwargs["sampling_params"]
    assert (params.max_tokens, params.temperature, params.seed) == (128, 0.7, 11)
    assert client.kwargs["num_samples"] == 1 and client.future.timeout == 9.0
