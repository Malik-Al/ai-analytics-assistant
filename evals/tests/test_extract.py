from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from olist_eval.extract import from_react, from_workflow

RESULT = {"columns": ["revenue"], "rows": [[6155806.98]], "row_count": 1, "truncated": False}


def call(name: str, call_id: str, **args) -> AIMessage:
    """AIMessage in which the LLM asks for one tool call."""
    return AIMessage("", tool_calls=[{"name": name, "args": args, "id": call_id}])


def test_workflow_data_turn():
    table = {"columns": ["revenue"], "rows": [[6155806.98]], "truncated": False}
    state = {"route": "data", "sql": "select 1", "table": table, "attempts": 2, "answer": "R$"}

    outcome = from_workflow(state)

    assert outcome.route == "data"
    assert outcome.sql == "select 1"
    assert outcome.table == table
    assert outcome.sql_attempts == 2
    assert outcome.answer == "R$"


def test_workflow_fields_reset_to_none():
    outcome = from_workflow({"route": "docs", "answer": None, "attempts": None})
    assert outcome.answer == ""
    assert outcome.sql_attempts == 0


def test_react_takes_table_from_successful_sql_after_retry():
    messages = [
        HumanMessage("What was the total revenue in 2017?"),
        call("search_docs", "a", query="revenue"),
        ToolMessage("revenue = sum(price)", tool_call_id="a"),
        call("run_readonly_sql", "b", sql="select nope"),
        ToolMessage('column "nope" does not exist', tool_call_id="b", status="error"),
        call("run_readonly_sql", "c", sql="select sum(price)"),
        ToolMessage("6155806.98", tool_call_id="c", artifact={"structured_content": RESULT}),
        AIMessage("R$ 6,155,806.98"),
    ]

    outcome = from_react(messages)

    assert outcome.route == "data"
    assert outcome.sql == "select sum(price)"
    assert outcome.table == {"columns": ["revenue"], "rows": [[6155806.98]], "truncated": False}
    assert outcome.sql_attempts == 2
    assert outcome.answer == "R$ 6,155,806.98"


def test_react_failed_sql_gives_no_table():
    messages = [
        call("run_readonly_sql", "b", sql="select nope"),
        ToolMessage("error", tool_call_id="b", status="error"),
        AIMessage("I could not get the data."),
    ]

    outcome = from_react(messages)

    assert outcome.sql == "select nope"
    assert outcome.table is None
    assert outcome.sql_attempts == 1


def test_react_without_sql_is_docs_route():
    outcome = from_react([HumanMessage("What is AOV?"), AIMessage("AOV is ...")])
    assert outcome.route == "docs"
    assert outcome.sql is None
    assert outcome.answer == "AOV is ..."


def test_react_stopped_on_tool_call_has_no_answer():
    # recursion limit hit: the last message still asks for a tool
    outcome = from_react([HumanMessage("q"), call("list_tables", "a")])
    assert outcome.answer == ""
