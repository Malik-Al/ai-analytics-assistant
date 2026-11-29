import pytest
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.tools import ToolException, tool

from olist_agent.prompts import ANSWER_PROMPT, ROUTER_PROMPT
from olist_agent.workflow import MAX_SQL_ATTEMPTS, Route, SqlQuery, build_workflow
from tests.fakes import ScriptedModel

pytestmark = pytest.mark.anyio

# every scenario ends with the answer node calling the LLM once
ANSWER = AIMessage(content="The answer.")


@pytest.fixture
def anyio_backend():
    return "asyncio"


@tool
def search_docs(query: str) -> str:
    """Search the knowledge base."""
    return f"Docs for: {query}"


@tool(response_format="content_and_artifact")
def list_tables() -> tuple[str, dict]:
    """List warehouse tables."""
    tables = [{"table_name": "fct_orders"}, {"table_name": "dim_date"}]
    return "fct_orders, dim_date", {"structured_content": {"result": tables}}


@tool
def describe_table(table_name: str) -> str:
    """Describe one table."""
    return f"Columns of {table_name}"


@tool
def run_readonly_sql(sql: str) -> str:
    """Run one SELECT."""
    if "nope" in sql:
        raise ToolException('column "nope" does not exist')
    return '{"rows": [[6155806.98]]}'


# like the MCP adapter: a server error comes back as a ToolMessage with status="error"
run_readonly_sql.handle_tool_error = True

TOOLS = [search_docs, list_tables, describe_table, run_readonly_sql]


async def test_router_returns_route():
    model = ScriptedModel([Route(route="docs"), ANSWER])
    workflow = build_workflow(model, TOOLS)

    result = await workflow.ainvoke({"question": "What is AOV?"})

    assert result["route"] == "docs"
    assert model.schemas == [Route, SqlQuery]
    system, human = model.calls[0]
    assert isinstance(system, SystemMessage) and system.content == ROUTER_PROMPT
    assert isinstance(human, HumanMessage) and human.content == "What is AOV?"


async def test_search_docs_runs_without_llm():
    model = ScriptedModel([Route(route="docs"), ANSWER])
    workflow = build_workflow(model, TOOLS)

    result = await workflow.ainvoke({"question": "What is AOV?"})

    assert result["docs"] == "Docs for: What is AOV?"
    assert len(model.calls) == 2  # router + answer; search_docs is called by code


async def test_docs_route_answers_from_docs_without_sql():
    model = ScriptedModel([Route(route="docs"), ANSWER])
    workflow = build_workflow(model, TOOLS)

    result = await workflow.ainvoke({"question": "What is AOV?"})

    assert result["answer"] == "The answer."
    assert "sql" not in result
    system, human = model.calls[1]
    assert system.content == ANSWER_PROMPT
    assert "Docs for: What is AOV?" in human.content


async def test_data_route_loads_schema_of_every_table():
    model = ScriptedModel([Route(route="data"), SqlQuery(sql="select 1"), ANSWER])
    workflow = build_workflow(model, TOOLS)

    result = await workflow.ainvoke({"question": "Revenue in 2017?"})

    assert result["schema"] == "Columns of fct_orders\n\nColumns of dim_date"
    assert len(model.calls) == 3  # router + write_sql + answer; the schema is loaded by code


async def test_write_sql_gets_question_docs_and_schema():
    model = ScriptedModel(
        [Route(route="data"), SqlQuery(sql="select sum(price) from fct_order_items"), ANSWER]
    )
    workflow = build_workflow(model, TOOLS)

    result = await workflow.ainvoke({"question": "Revenue in 2017?"})

    assert result["sql"] == "select sum(price) from fct_order_items"
    context = model.calls[1][1].content  # 2nd LLM call, the HumanMessage
    assert "Question: Revenue in 2017?" in context
    assert "Docs for: Revenue in 2017?" in context
    assert "Columns of fct_orders" in context
    assert "previous SQL failed" not in context


async def test_answer_gets_sql_and_result():
    model = ScriptedModel([Route(route="data"), SqlQuery(sql="select 1"), ANSWER])
    workflow = build_workflow(model, TOOLS)

    result = await workflow.ainvoke({"question": "Revenue in 2017?"})

    assert result["answer"] == "The answer."
    context = model.calls[2][1].content  # 3rd LLM call: answer
    assert "SQL:\nselect 1" in context
    assert 'Result:\n{"rows": [[6155806.98]]}' in context


async def test_sql_error_is_retried_with_the_error_message():
    model = ScriptedModel(
        [Route(route="data"), SqlQuery(sql="select nope"), SqlQuery(sql="select 1"), ANSWER]
    )
    workflow = build_workflow(model, TOOLS)

    result = await workflow.ainvoke({"question": "Revenue in 2017?"})

    assert result["attempts"] == 2
    assert result["error"] is None
    assert result["result"] == '{"rows": [[6155806.98]]}'
    retry_context = model.calls[2][1].content  # 3rd LLM call: write_sql again
    assert "Your previous SQL failed:\nselect nope" in retry_context
    assert 'column "nope" does not exist' in retry_context


async def test_sql_retries_stop_after_max_attempts():
    model = ScriptedModel(
        [Route(route="data")] + [SqlQuery(sql="select nope")] * MAX_SQL_ATTEMPTS + [ANSWER]
    )
    workflow = build_workflow(model, TOOLS)

    result = await workflow.ainvoke({"question": "Revenue in 2017?"})

    assert result["attempts"] == MAX_SQL_ATTEMPTS
    assert 'column "nope" does not exist' in result["error"]
    # router + 3 SQL attempts + answer, no 4th attempt
    assert len(model.calls) == 1 + MAX_SQL_ATTEMPTS + 1
    # the answer node is told that the SQL failed, so it does not invent a number
    assert "SQL failed:" in model.calls[-1][1].content
