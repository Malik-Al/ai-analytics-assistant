"""Fake LLM for graph tests: replays scripted AIMessages instead of calling OpenAI."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.tools import BaseTool


class FakeToolModel(GenericFakeChatModel):
    """Returns the next scripted message on each call and records what it was given."""

    bound_tools: list[str] = []
    seen_messages: list[list[Any]] = []

    def bind_tools(self, tools: Sequence[BaseTool], **kwargs: Any) -> FakeToolModel:
        self.bound_tools = [t.name for t in tools]
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        self.seen_messages.append(list(messages))
        return super()._generate(messages, stop=stop, run_manager=run_manager, **kwargs)


class ScriptedModel:
    """Fake LLM for the workflow: replies with scripted objects in order.

    with_structured_output() returns the same script, so a test lists
    Route(...), SqlQuery(...) and AIMessage(...) in the order the nodes call the LLM.
    """

    def __init__(self, replies: list[Any]) -> None:
        self.replies = list(replies)
        self.calls: list[list[Any]] = []
        self.schemas: list[type] = []

    def with_structured_output(self, schema: type) -> ScriptedModel:
        self.schemas.append(schema)
        return self

    async def ainvoke(self, messages: list[Any]) -> Any:
        self.calls.append(messages)
        return self.replies.pop(0)
