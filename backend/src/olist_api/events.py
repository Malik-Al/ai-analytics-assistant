"""Workflow run -> Server-Sent Events for the web UI."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator

from fastapi.sse import ServerSentEvent
from langchain_core.messages import AIMessageChunk
from langgraph.graph.state import CompiledStateGraph

logger = logging.getLogger(__name__)

ANSWER_NODE = "answer"


async def chat_events(
    workflow: CompiledStateGraph, question: str, thread_id: str
) -> AsyncIterator[ServerSentEvent]:
    """Run one turn and yield: thread, step*, sql*, result?, token*, then done (or error)."""
    yield ServerSentEvent(event="thread", data={"thread_id": thread_id})
    config = {"configurable": {"thread_id": thread_id}}
    turn: dict = {}  # what the nodes of THIS turn returned (no leftovers from earlier turns)
    try:
        # two modes at once: chunks come as (mode, chunk) tuples
        async for mode, chunk in workflow.astream(
            {"question": question}, config, stream_mode=["updates", "messages"]
        ):
            if mode == "messages":
                # (message, metadata): LLM tokens of every node, plus whole messages that
                # nodes return; only the answer node's tokens (chunks) go to the UI
                token, metadata = chunk
                is_token = isinstance(token, AIMessageChunk)
                if is_token and metadata["langgraph_node"] == ANSWER_NODE and token.text:
                    yield ServerSentEvent(event="token", data={"text": token.text})
                continue
            # updates: {node_name: what the node returned}, after each node
            for node, update in chunk.items():
                yield ServerSentEvent(event="step", data={"node": node})
                # contextualize resets sql/table to None at the start of a turn: skip those
                if update.get("sql"):
                    yield ServerSentEvent(event="sql", data={"sql": update["sql"]})
                if update.get("table"):
                    yield ServerSentEvent(event="result", data=update["table"])
                turn.update(update)
    except Exception:
        logger.exception("chat turn failed (thread %s)", thread_id)
        yield ServerSentEvent(event="error", data={"message": "The assistant failed to answer."})
        return
    yield ServerSentEvent(
        event="done", data={"answer": turn.get("answer", ""), "sql": turn.get("sql")}
    )
