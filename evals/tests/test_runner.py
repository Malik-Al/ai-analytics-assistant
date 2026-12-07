import pytest
from langchain_core.language_models import GenericFakeChatModel

from olist_eval.cases import GoldenCase
from olist_eval.runner import run_case, run_cases, run_reference
from tests.fakes import ROWS, outcome, run_readonly_sql, usage_message

pytestmark = pytest.mark.anyio

REVENUE = GoldenCase(
    id="revenue_2017",
    question="What was the total revenue in 2017?",
    lang="en",
    route="data",
    reference_sql="select sum(price) from fct_order_items",
)
ANSWER = "Total revenue in 2017 was R$ 6,155,806.98."


@pytest.fixture
def anyio_backend():
    return "asyncio"


async def test_reference_sql_returns_rows():
    assert await run_reference(run_readonly_sql, "select 1") == (ROWS, None)


async def test_broken_reference_sql_returns_error():
    rows, error = await run_reference(run_readonly_sql, "select nope")
    assert rows is None
    assert "nope" in error


async def test_run_case_scores_the_agent_answer():
    questions = []

    async def ask(question: str):
        questions.append(question)
        return outcome(ANSWER)

    run = await run_case(REVENUE, ask, run_readonly_sql)

    assert questions == [REVENUE.question]
    assert run.expected == ROWS
    assert run.score.passed
    assert run.error is None
    assert run.latency_s >= 0


async def test_run_case_counts_tokens_of_all_llm_calls():
    model = GenericFakeChatModel(
        messages=iter([usage_message("SELECT ...", 100), usage_message(ANSWER, 50)])
    )

    async def ask(question: str):
        await model.ainvoke(question)  # e.g. write_sql
        reply = await model.ainvoke(question)  # e.g. answer
        return outcome(reply.text)

    run = await run_case(REVENUE, ask, run_readonly_sql)

    assert run.tokens == 150


async def test_agent_error_is_recorded_and_fails_the_case():
    async def ask(question: str):
        raise RuntimeError("OpenAI is down")

    run = await run_case(REVENUE, ask, run_readonly_sql)

    assert run.error == "RuntimeError: OpenAI is down"
    assert run.outcome.answer == ""
    assert not run.score.passed


async def test_broken_reference_fails_the_case():
    case = REVENUE.model_copy(update={"reference_sql": "select nope"})

    async def ask(question: str):
        return outcome(ANSWER)

    run = await run_case(case, ask, run_readonly_sql)

    assert "nope" in run.reference_error
    assert run.score.result_ok is False


async def test_run_cases_goes_on_after_an_error_and_reports_each_run():
    second = REVENUE.model_copy(update={"id": "second"})
    calls = 0

    async def ask(question: str):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise RuntimeError("boom")
        return outcome(ANSWER)

    reported = []
    runs = await run_cases([REVENUE, second], ask, run_readonly_sql, on_result=reported.append)

    assert [r.case.id for r in runs] == ["revenue_2017", "second"]
    assert [r.score.passed for r in runs] == [False, True]
    assert reported == runs
