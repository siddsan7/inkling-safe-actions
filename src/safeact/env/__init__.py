"""Sandbox, effect classifier, confirmation protocol, guard and reward (plan §3 to §5).

Everything here is a pure function of a task manifest and the agent's tool calls:
no network, no model, no wall clock. That is what makes scores replayable.
"""
