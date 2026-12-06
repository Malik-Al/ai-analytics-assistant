"""Explicit workflow: code decides the order of steps, the LLM only routes, writes SQL and answers.

START -> contextualize -> route -> search_docs
search_docs --docs--> answer -> END
search_docs --data--> load_schema -> write_sql -> run_sql -> answer -> END
                                     ^--- SQL error (back from run_sql), max 3 tries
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


class QueryTable(TypedDict):
    """SQL result as data (for the UI table and chart); the LLM gets it as text in `result`."""

    columns: list[str]
    rows: list[list]
    truncated: bool  # the server cut the result at its row limit


class WorkflowState(TypedDict, total=False):
    # conversation history (user questions and answers), kept across turns by the checkpointer
    messages: Annotated[list[AnyMessage], add_messages]
    question: str
    # per-turn fields: reset by contextualize at the start of every turn (TURN_RESET)
    route: Literal["data", "docs"] | None
    docs: str | None
    schema: str | None
    sql: str | None
    result: str | None
    table: QueryTable | None
    error: str | None
    attempts: int
    answer: str | None


# The checkpointer keeps the whole state between turns: without this reset a docs turn
# would still carry the sql/table of the previous data turn.
TURN_RESET: WorkflowState = {
    "route": None,
    "docs": None,
    "schema": None,
    "sql": None,
    "result": None,
    "table": None,
    "error": None,
    "attempts": 0,
    "answer": None,
}


async def call_tool(tool: BaseTool, args: dict) -> ToolMessage:
    """Call a tool from code (not from the LLM). A tool-call dict makes it return a ToolMessage
    with status "success"/"error" instead of raising."""
    call = {"type": "tool_call", "id": f"call_{uuid4().hex[:8]}", "name": tool.name, "args": args}
    return await tool.ainvoke(call)


def sql_context(state: WorkflowState) -> str:
    """Text for the SQL writer: question, knowledge base, tables and the last error, if any."""
    context = (
        f"Question: {state['question']}\n\n"
        f"Knowledge base:\n{state['docs']}\n\n"
        f"Tables:\n{state['schema']}"
    )
    if state.get("error"):
        context += f"\n\nYour previous SQL failed:\n{state['sql']}\nError: {state['error']}"
    return context


def answer_context(state: WorkflowState) -> str:
    """Text for the final answer: question, knowledge base and, for data questions, SQL + result."""
    context = f"Question: {state['question']}\n\nKnowledge base:\n{state['docs']}"
    if state["route"] == "data":
        context += f"\n\nSQL:\n{state['sql']}\n\n"
        context += (
            f"SQL failed: {state['error']}" if state.get("error") else f"Result:\n{state['result']}"
        )
    # Repeated at the end on purpose: otherwise gpt-4o-mini drifts to Portuguese
    # (the language of the Olist data).
    context += f"\n\nReply in the language of this question: {state['question']}"
    return context


def after_search_docs(state: WorkflowState) -> Literal["load_schema", "answer"]:
    """Data questions go to SQL, docs questions go straight to the answer."""
    if state["route"] == "data":
        return "load_schema"
    return "answer"


def after_run_sql(state: WorkflowState) -> Literal["write_sql", "answer"]:
    """Retry the SQL with the error message, at most MAX_SQL_ATTEMPTS times in total."""
    if state.get("error") and state["attempts"] < MAX_SQL_ATTEMPTS:
        return "write_sql"
    return "answer"


class WorkflowNodes:
    """The workflow's nodes. Dependencies come through the constructor (DI):
    the real LLM and MCP tools in the CLI, fakes in tests."""

    def __init__(self, model: BaseChatModel, tools: list[BaseTool]) -> None:
        self._model = model
        self._tools = {t.name: t for t in tools}
        self._router = model.with_structured_output(Route)
        self._sql_writer = model.with_structured_output(SqlQuery)

    async def contextualize(self, state: WorkflowState) -> dict:
        """Start a turn: reset per-turn fields, turn a follow-up into a standalone question."""
        question = state["question"]
        turn = {**TURN_RESET, "messages": [HumanMessage(question)]}
        history = state.get("messages", [])
        if not history:
            return turn
        rewritten = await self._model.ainvoke(
            [SystemMessage(CONTEXTUALIZE_PROMPT), *history, HumanMessage(question)]
        )
        return {**turn, "question": rewritten.text}

    async def route(self, state: WorkflowState) -> dict:
        decision = await self._router.ainvoke(
            [SystemMessage(ROUTER_PROMPT), HumanMessage(state["question"])]
        )
        return {"route": decision.route}

    async def search_docs(self, state: WorkflowState) -> dict:
        found = await call_tool(self._tools["search_docs"], {"query": state["question"]})
        return {"docs": found.text}

    async def load_schema(self, state: WorkflowState) -> dict:
        listed = await call_tool(self._tools["list_tables"], {})
        tables = listed.artifact["structured_content"]["result"]
        described = [
            await call_tool(self._tools["describe_table"], {"table_name": t["table_name"]})
            for t in tables
        ]
        return {"schema": "\n\n".join(d.text for d in described)}

    async def write_sql(self, state: WorkflowState) -> dict:
        query = await self._sql_writer.ainvoke(
            [SystemMessage(SQL_PROMPT), HumanMessage(sql_context(state))]
        )
        return {"sql": query.sql}

    async def run_sql(self, state: WorkflowState) -> dict:
        executed = await call_tool(self._tools["run_readonly_sql"], {"sql": state["sql"]})
        attempts = state.get("attempts", 0) + 1
        if executed.status == "error":
            return {"error": executed.text, "attempts": attempts}
        data = executed.artifact["structured_content"]  # MCP outputSchema: QueryResult
        table = QueryTable(columns=data["columns"], rows=data["rows"], truncated=data["truncated"])
        return {"result": executed.text, "table": table, "error": None, "attempts": attempts}

    async def answer(self, state: WorkflowState) -> dict:
        reply = await self._model.ainvoke(
            [SystemMessage(ANSWER_PROMPT), HumanMessage(answer_context(state))]
        )
        return {"answer": reply.text, "messages": [AIMessage(reply.text)]}


def build_workflow(
    model: BaseChatModel,
    tools: list[BaseTool],
    *,
    checkpointer: BaseCheckpointSaver | None = None,
) -> CompiledStateGraph:
    nodes = WorkflowNodes(model, tools)
    graph = StateGraph(WorkflowState)
    # add_sequence adds the nodes and the edges between them; the node name is the method name.
    graph.add_sequence([nodes.contextualize, nodes.route, nodes.search_docs])
    graph.add_sequence([nodes.load_schema, nodes.write_sql, nodes.run_sql])
    graph.add_node(nodes.answer)
    graph.add_edge(START, "contextualize")
    graph.add_conditional_edges("search_docs", after_search_docs)
    graph.add_conditional_edges("run_sql", after_run_sql)
    graph.add_edge("answer", END)
    return graph.compile(checkpointer=checkpointer)
