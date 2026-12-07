"""What the agent did in one run: route, SQL, result table, answer — for both agent modes."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from langchain_core.messages import AIMessage, AnyMessage, ToolMessage
from olist_agent.workflow import QueryTable

SQL_TOOL = "run_readonly_sql"


@dataclass(frozen=True)
class AgentOutcome:
    answer: str
    route: str | None  # "data" | "docs"; None if the agent failed before routing
    sql: str | None  # the last SQL the agent ran (it may have failed)
    table: QueryTable | None  # result of the last successful SQL
    sql_attempts: int


def from_workflow(state: Mapping[str, Any]) -> AgentOutcome:
    """Workflow mode: every step writes its own field in the state."""
    return AgentOutcome(
        answer=state.get("answer") or "",
        route=state.get("route"),
        sql=state.get("sql"),
        table=state.get("table"),
        sql_attempts=state.get("attempts") or 0,
    )


def from_react(messages: Sequence[AnyMessage]) -> AgentOutcome:
    """ReAct mode: only messages, so find run_readonly_sql calls and their ToolMessages."""
    sql_by_call: dict[str, str] = {}  # tool_call_id -> SQL the LLM asked to run
    sql, table = None, None
    for message in messages:
        if isinstance(message, AIMessage):
            for call in message.tool_calls:
                if call["name"] == SQL_TOOL:
                    sql_by_call[call["id"]] = call["args"].get("sql", "")
        elif isinstance(message, ToolMessage) and message.tool_call_id in sql_by_call:
            sql = sql_by_call[message.tool_call_id]
            if message.status != "error" and message.artifact:
                data = message.artifact["structured_content"]
                table = QueryTable(
                    columns=data["columns"], rows=data["rows"], truncated=data["truncated"]
                )

    last = messages[-1] if messages else None
    answer = last.text if isinstance(last, AIMessage) and not last.tool_calls else ""
    return AgentOutcome(
        answer=answer,
        route="data" if sql_by_call else "docs",  # ReAct has no router: data = it ran SQL
        sql=sql,
        table=table,
        sql_attempts=len(sql_by_call),
    )
