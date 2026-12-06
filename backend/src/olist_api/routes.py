"""HTTP endpoints. They only translate HTTP <-> workflow; the agent logic lives in olist-agent."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, Request
from fastapi.sse import EventSourceResponse, ServerSentEvent
from langgraph.graph.state import CompiledStateGraph

from olist_api.events import chat_events
from olist_api.schemas import ChatRequest, ChatResponse

router = APIRouter(prefix="/api")


def get_workflow(request: Request) -> CompiledStateGraph:
    """The workflow built once in lifespan."""
    return request.app.state.workflow


Workflow = Annotated[CompiledStateGraph, Depends(get_workflow)]


@router.post("/chat")
async def chat(body: ChatRequest, workflow: Workflow) -> ChatResponse:
    thread_id = body.thread_id or uuid4().hex
    config = {"configurable": {"thread_id": thread_id}}
    state = await workflow.ainvoke({"question": body.question}, config)
    # state is the whole conversation state: sql may be left from an earlier turn,
    # so it belongs to this answer only when this turn took the data route
    sql = state.get("sql") if state.get("route") == "data" else None
    return ChatResponse(thread_id=thread_id, answer=state["answer"], sql=sql)


@router.post("/chat/stream", response_class=EventSourceResponse)
async def chat_stream(body: ChatRequest, workflow: Workflow) -> AsyncIterator[ServerSentEvent]:
    thread_id = body.thread_id or uuid4().hex
    async for event in chat_events(workflow, body.question, thread_id):
        yield event
