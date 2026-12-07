"""Fakes for evals tests: SQL tool, LLM and graphs — no MCP server, no OpenAI."""

from langchain_core.language_models import GenericFakeChatModel
from langchain_core.messages import AIMessage
from langchain_core.tools import ToolException, tool

from olist_eval.extract import AgentOutcome

ROWS = [[6155806.98]]
TABLE = {"columns": ["revenue"], "rows": ROWS, "truncated": False}


@tool(response_format="content_and_artifact")
def run_readonly_sql(sql: str) -> tuple[str, dict]:
    """Run one SELECT."""
    if "nope" in sql:
        raise ToolException('column "nope" does not exist')
    data = {**TABLE, "row_count": len(ROWS)}
    return str(ROWS), {"structured_content": data}


# like the MCP adapter: a server error comes back as a ToolMessage with status="error"
run_readonly_sql.handle_tool_error = True


def usage_message(text: str, total_tokens: int) -> AIMessage:
    """What ChatOpenAI returns: usage_metadata + model_name (the usage callback needs both)."""
    return AIMessage(
        text,
        usage_metadata={
            "input_tokens": total_tokens - 1,
            "output_tokens": 1,
            "total_tokens": total_tokens,
        },
        response_metadata={"model_name": "fake-model"},
    )


def outcome(answer: str, route: str = "data", table: dict | None = TABLE) -> AgentOutcome:
    return AgentOutcome(answer=answer, route=route, sql="select ...", table=table, sql_attempts=1)


class ToolCallingFake(GenericFakeChatModel):
    """Fake LLM for the real ReAct graph: replays scripted AIMessages, accepts bind_tools."""

    def bind_tools(self, tools, **kwargs):
        return self


class FakeGraph:
    """Duck-typed compiled graph: records ainvoke calls and returns a fixed state."""

    def __init__(self, state: dict) -> None:
        self.state = state
        self.calls: list[tuple[dict, dict | None]] = []

    async def ainvoke(self, payload: dict, config: dict | None = None) -> dict:
        self.calls.append((payload, config))
        return self.state
