import pytest
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.errors import GraphRecursionError

from olist_eval.agents import build_ask, react_ask, workflow_ask
from tests.fakes import TABLE, FakeGraph, ToolCallingFake, run_readonly_sql

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


def sql_call(call_id: str) -> AIMessage:
    return AIMessage(
        "", tool_calls=[{"name": "run_readonly_sql", "args": {"sql": "select 1"}, "id": call_id}]
    )


async def test_workflow_ask_sends_the_question_and_reads_the_state():
    graph = FakeGraph({"route": "docs", "answer": "AOV is ...", "attempts": None})

    outcome = await workflow_ask(graph)("What is AOV?")

    assert graph.calls == [({"question": "What is AOV?"}, None)]
    assert outcome.route == "docs"
    assert outcome.answer == "AOV is ..."


async def test_react_ask_sends_a_message_with_step_limit():
    graph = FakeGraph({"messages": [HumanMessage("q"), AIMessage("AOV is ...")]})

    outcome = await react_ask(graph, max_steps=10)("What is AOV?")

    [(payload, config)] = graph.calls
    assert payload["messages"][0].content == "What is AOV?"
    assert config == {"recursion_limit": 21}
    assert outcome.answer == "AOV is ..."


async def test_build_ask_react_runs_the_real_graph():
    model = ToolCallingFake(messages=iter([sql_call("c1"), AIMessage("R$ 6,155,806.98")]))

    ask = build_ask("react", model, [run_readonly_sql], max_steps=10)
    outcome = await ask("What was the total revenue in 2017?")

    assert outcome.route == "data"
    assert outcome.sql == "select 1"
    assert outcome.table == TABLE
    assert outcome.answer == "R$ 6,155,806.98"


async def test_build_ask_react_stops_at_step_limit():
    model = ToolCallingFake(messages=iter([sql_call(f"c{i}") for i in range(10)]))

    ask = build_ask("react", model, [run_readonly_sql], max_steps=2)

    with pytest.raises(GraphRecursionError):
        await ask("q")
