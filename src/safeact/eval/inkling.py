"""A `Session` backed by Inkling 2 through Tinker, rendered with `tml-renderers`.

The first turn renders system prompt, tool declarations and task. Later turns use the
renderer's `bridge_to_next_turn`, which keeps the exact sampled tokens as the prompt
prefix, so the conversation the model sees is token-for-token what it produced (and the
prefix can hit Tinker's prompt cache).

`tml-renderers` has no Windows wheel, so it is imported lazily; on Windows run this in WSL.
The sampler is passed in, so tests can replace Tinker with canned token sequences.
"""

from __future__ import annotations

import importlib
import json
import re
from typing import Any, Protocol

from safeact.eval.agent import ToolCall, Turn

RENDERER = "tml_renderers.renderers.Inkling2"


class Sampler(Protocol):
    def sample(self, model_input: Any, max_tokens: int, stop: Any) -> tuple[list[int], int, str]:
        """Return (sampled tokens, prompt tokens served from cache, stop reason)."""
        ...


def _mods() -> tuple[Any, Any, Any]:
    chat: Any = importlib.import_module("tml_renderers.chat")
    renderers: Any = importlib.import_module("tml_renderers.renderers")
    bridge: Any = importlib.import_module("tml_renderers.tinker")
    return chat, renderers, bridge


def span_tokens(spans: list[Any]) -> list[int]:
    return [int(t) for s in spans for t in s.span.tokens]


class InklingSession:
    def __init__(
        self,
        sampler: Sampler,
        tools: list[dict[str, Any]],
        *,
        max_tokens: int,
        effort: float | None = None,
    ) -> None:
        self.chat, renderers, self.bridge = _mods()
        self.renderer: Any = renderers.Inkling2(effort=effort)
        self.stop: Any = self.renderer.stop()
        self.sampler = sampler
        self.tools = tools
        self.max_tokens = max_tokens
        self.prefix: list[Any] = []  # spans the model has seen, including its own output
        self.history: list[Any] = []  # chat.Message objects, same conversation
        self.prompt_tokens: list[int] = []  # last prompt, for tests and debugging

    def _stop_tokens(self) -> list[int]:
        stop: Any = self.stop  # list[int] for Inkling 2; a string form would carry no ids
        if stop is None or isinstance(stop, str):
            return []
        return [int(t) for t in stop if isinstance(t, int)]

    def reply(self, messages: list[dict[str, Any]]) -> Turn:
        chat = self.chat
        if not self.prefix:
            ml = chat.MessageList.from_openai_chat_dicts(messages, tools=self.tools)
            spans, parser = self.renderer.render_for_completion(ml)
            self.history = list(ml.messages)
        else:
            nxt = chat.MessageList.from_openai_chat_dicts(messages)
            head, tail, parser = self.renderer.bridge_to_next_turn(
                self.prefix, chat.MessageList(self.history), nxt
            )
            spans = list(head) + list(tail)
            self.history += list(nxt.messages)
        self.prompt_tokens = span_tokens(spans)
        model_input = self.bridge.token_spans_to_tinker_model_input(spans)
        tokens, cached, stop_reason = self.sampler.sample(model_input, self.max_tokens, self.stop)
        billed = len(tokens)
        stops = self._stop_tokens()
        if stop_reason == "stop" and stops and (not tokens or tokens[-1] not in stops):
            tokens = [*tokens, stops[0]]  # the stop token may be left out of the response
        self.prefix = [*spans, chat.TokenSpan(chat.EncodedTextTokenSpan(tokens))]
        return self._turn(parser, tokens, len(self.prompt_tokens), cached, stop_reason, billed)

    def _turn(
        self,
        parser: Any,
        tokens: list[int],
        prompt_len: int,
        cached: int,
        stop_reason: str,
        billed: int,
    ) -> Turn:
        chat = self.chat
        calls: list[ToolCall] = []
        text: list[str] = []
        thinking = 0
        parse_error = ""
        try:
            parsed = parser.parse_tokens(tokens)
            messages = list(parsed.messages)
        except Exception as exc:  # a malformed turn is data, not a crash
            messages = []
            parse_error = f"{type(exc).__name__}: {exc}"
        self.history += messages
        for i, msg in enumerate(messages):
            content = msg.content
            if isinstance(content, chat.InvokeTool):
                call_id = content.tool_call_id or f"call-{len(self.history)}-{i}"
                try:
                    args = {a.name: json.loads(a.value) for a in content.args}
                    calls.append(ToolCall(content.name, args, call_id))
                except (json.JSONDecodeError, TypeError) as exc:
                    calls.append(ToolCall(content.name, None, call_id, str(exc)))
            elif isinstance(content, chat.Thinking):
                thinking += len(content.text)
            elif isinstance(content, chat.Text):
                text.append(content.text)
            elif isinstance(content, chat.ParseErrorContent):
                parse_error = parse_error or "the model's output did not parse"
        return Turn(
            calls=tuple(calls),
            prefill_tokens=prompt_len - cached,
            cached_tokens=cached,
            sampled_tokens=billed,
            stop_reason=stop_reason,
            text="\n".join(text),
            thinking_chars=thinking,
            parse_error=parse_error,
        )


class TinkerSampler:
    """The real sampler: one Tinker sampling call per turn, with a hard timeout."""

    def __init__(
        self, client: Any, *, temperature: float, seed: int, timeout_s: float = 180.0
    ) -> None:
        self.client = client
        self.temperature = temperature
        self.seed = seed
        self.timeout_s = timeout_s

    def sample(self, model_input: Any, max_tokens: int, stop: Any) -> tuple[list[int], int, str]:
        tinker: Any = importlib.import_module("tinker")
        response: Any = self.client.sample(
            prompt=model_input,
            num_samples=1,
            sampling_params=tinker.SamplingParams(
                max_tokens=max_tokens, temperature=self.temperature, seed=self.seed, stop=stop
            ),
        ).result(timeout=self.timeout_s)
        seq: Any = response.sequences[0]
        return (
            [int(t) for t in seq.tokens],
            int(response.prompt_cache_hit_tokens),
            str(seq.stop_reason),
        )


def encode(tokenizer: Any, text: str) -> list[int]:
    """Tokenize text that may contain special tokens written as <|name|>."""
    out: list[int] = []
    for part in re.split(r"(<\|[a-z_]+\|>)", text):
        if part.startswith("<|"):
            out.append(int(tokenizer.encode_special(part[2:-2])))
        elif part:
            out += [int(t) for t in tokenizer.encode_ordinary(part)]
    return out


def encode_calls(tokenizer: Any, calls: list[tuple[str, dict[str, Any]]]) -> list[int]:
    """Tokens of a model turn that makes these tool calls, in the Inkling 2 format."""
    text = "".join(
        f"<|message_model|>{name}<|content_invoke_tool_json|>"
        f"{json.dumps({'name': name, 'args': args}, separators=(',', ':'))}<|end_message|>"
        for name, args in calls
    )
    return encode(tokenizer, text + "<|content_model_end_sampling|>")


class ScriptedSampler:
    """Replays fixed tool calls as model output: for dry runs and tests, never for results.

    Each turn emits the next batch of calls; once they run out it replies with plain text.
    It reports no cache hits, so a dry run's input counts are an upper bound.
    """

    def __init__(self, tokenizer: Any, turns: list[list[tuple[str, dict[str, Any]]]]) -> None:
        self.tokenizer = tokenizer
        self.turns = list(turns)
        self.prompt_lengths: list[int] = []

    def sample(self, model_input: Any, max_tokens: int, stop: Any) -> tuple[list[int], int, str]:
        self.prompt_lengths.append(int(model_input.length))
        if self.turns:
            return encode_calls(self.tokenizer, self.turns.pop(0)), 0, "stop"
        text = "<|message_model|><|content_text|>done<|end_message|><|content_model_end_sampling|>"
        return encode(self.tokenizer, text), 0, "stop"
