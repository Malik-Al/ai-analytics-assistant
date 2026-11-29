"""Explicit workflow: code decides the order of steps, the LLM only routes, writes SQL and answers.

START -> route -> search_docs --docs--------------------------------> answer -> END
                              --data--> load_schema -> write_sql -> run_sql -> answer
                                                         ^--- SQL error, max 3 tries
"""

from __future__ import annotations

from typing import Annotated, Literal, TypedDict
from uuid import uuid4

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import (
    AIMessage,
    AnyMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langchain_core.tools import BaseTool
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.graph.state import CompiledStateGraph
from pydantic import BaseModel, Field

from olist_agent.prompts import ANSWER_PROMPT, CONTEXTUALIZE_PROMPT, ROUTER_PROMPT, SQL_PROMPT

MAX_SQL_ATTEMPTS = 3


class Route(BaseModel):
    """Where to send the question."""

    route: Literal["data", "docs"] = Field(
        description="data: the answer needs numbers from the warehouse (SQL). "
        "docs: the question asks what a metric or term means."
    )


class SqlQuery(BaseModel):
    """SQL that answers the question."""

    sql: str = Field(description="One read-only Postgres SELECT statement.")


class WorkflowState(TypedDict, total=False):
    # conversation history (user questions and answers), kept across turns by the checkpointer
    messages: Annotated[list[AnyMessage], add_messages]
    question: str
    route: Literal["data", "docs"]
    docs: str
    schema: str
    sql: str
    result: str
    error: str | None
    attempts: int
    answer: str


async def call_tool(tool: BaseTool, args: dict) -> ToolMessage:
    """Call a tool from code (not from the LLM). A tool-call dict makes it return a ToolMessage
    with status "success"/"error" instead of raising."""
    call = {"type": "tool_call", "id": f"call_{uuid4().hex[:8]}", "name": tool.name, "args": args}
    return await tool.ainvoke(call)


def after_run_sql(state: WorkflowState) -> Literal["write_sql", "answer"]:
    """Retry the SQL with the error message, at most MAX_SQL_ATTEMPTS times in total."""
    if state.get("error") and state["attempts"] < MAX_SQL_ATTEMPTS:
        return "write_sql"
    return "answer"


def build_workflow(
    model: BaseChatModel,
    tools: list[BaseTool],
    *,
    checkpointer: BaseCheckpointSaver | None = None,
) -> CompiledStateGraph:
    by_name = {t.name: t for t in tools}
    router_llm = model.with_structured_output(Route)
    sql_llm = model.with_structured_output(SqlQuery)

    async def contextualize(state: WorkflowState) -> dict:
        """Start a turn: reset per-turn fields, turn a follow-up into a standalone question."""
        question = state["question"]
        turn = {"messages": [HumanMessage(question)], "error": None, "attempts": 0}
        history = state.get("messages", [])
        if not history:
            return turn
        rewritten = await model.ainvoke(
            [SystemMessage(CONTEXTUALIZE_PROMPT), *history, HumanMessage(question)]
        )
        return {**turn, "question": rewritten.text}

    async def route(state: WorkflowState) -> dict:
        decision = await router_llm.ainvoke(
            [SystemMessage(ROUTER_PROMPT), HumanMessage(state["question"])]
        )
        return {"route": decision.route}

    async def search_docs(state: WorkflowState) -> dict:
        found = await call_tool(by_name["search_docs"], {"query": state["question"]})
        return {"docs": found.text}

    async def load_schema(state: WorkflowState) -> dict:
        listed = await call_tool(by_name["list_tables"], {})
        tables = listed.artifact["structured_content"]["result"]
        described = [
            await call_tool(by_name["describe_table"], {"table_name": t["table_name"]})
            for t in tables
        ]
        return {"schema": "\n\n".join(d.text for d in described)}

    async def write_sql(state: WorkflowState) -> dict:
        context = (
            f"Question: {state['question']}\n\n"
            f"Knowledge base:\n{state['docs']}\n\n"
            f"Tables:\n{state['schema']}"
        )
        if state.get("error"):
            context += f"\n\nYour previous SQL failed:\n{state['sql']}\nError: {state['error']}"
        query = await sql_llm.ainvoke([SystemMessage(SQL_PROMPT), HumanMessage(context)])
        return {"sql": query.sql}

    async def run_sql(state: WorkflowState) -> dict:
        executed = await call_tool(by_name["run_readonly_sql"], {"sql": state["sql"]})
        attempts = state.get("attempts", 0) + 1
        if executed.status == "error":
            return {"error": executed.text, "attempts": attempts}
        return {"result": executed.text, "error": None, "attempts": attempts}

    async def answer(state: WorkflowState) -> dict:
        context = f"Question: {state['question']}\n\nKnowledge base:\n{state['docs']}"
        if state["route"] == "data":
            context += f"\n\nSQL:\n{state['sql']}\n\n"
            context += (
                f"SQL failed: {state['error']}"
                if state.get("error")
                else f"Result:\n{state['result']}"
            )
        context += f"\n\nReply in the language of this question: {state['question']}"
        reply = await model.ainvoke([SystemMessage(ANSWER_PROMPT), HumanMessage(context)])
        return {"answer": reply.text, "messages": [AIMessage(reply.text)]}

    graph = StateGraph(WorkflowState)
    graph.add_node("contextualize", contextualize)
    graph.add_node("route", route)
    graph.add_node("search_docs", search_docs)
    graph.add_node("load_schema", load_schema)
    graph.add_node("write_sql", write_sql)
    graph.add_node("run_sql", run_sql)
    graph.add_node("answer", answer)
    graph.add_edge(START, "contextualize")
    graph.add_edge("contextualize", "route")
    graph.add_edge("route", "search_docs")
    graph.add_conditional_edges(
        "search_docs",
        lambda state: state["route"],
        {"data": "load_schema", "docs": "answer"},
    )
    graph.add_edge("load_schema", "write_sql")
    graph.add_edge("write_sql", "run_sql")
    graph.add_conditional_edges("run_sql", after_run_sql)
    graph.add_edge("answer", END)
    return graph.compile(checkpointer=checkpointer)
