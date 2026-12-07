import pytest

from olist_eval.cases import GoldenCase
from olist_eval.extract import AgentOutcome
from olist_eval.score import detect_lang, score_case

REVENUE = GoldenCase(
    id="revenue_2017",
    question="What was the total revenue in 2017?",
    lang="en",
    route="data",
    reference_sql="select sum(price) from fct_order_items",
)
AOV = GoldenCase(
    id="aov_definition",
    question="What is AOV?",
    lang="en",
    route="docs",
    must_mention=("Order",),
)
EXPECTED = [[6155806.98]]
EN_ANSWER = "Total revenue in 2017 was R$ 6,155,806.98 (sum of item prices)."


def data_outcome(answer: str = EN_ANSWER, rows=EXPECTED, route: str = "data") -> AgentOutcome:
    table = None if rows is None else {"columns": ["revenue"], "rows": rows, "truncated": False}
    return AgentOutcome(answer=answer, route=route, sql="select ...", table=table, sql_attempts=1)


@pytest.mark.parametrize(
    ("text", "lang"),
    [
        (EN_ANSWER, "en"),
        ("Выручка за 2017 год составила R$ 6,155,806.98.", "ru"),
        ("Os 5 estados com mais pedidos são: SP, RJ e MG.", "pt"),
        ("", None),
    ],
)
def test_detect_lang(text, lang):
    assert detect_lang(text) == lang


def test_correct_data_answer_passes():
    score = score_case(REVENUE, data_outcome(), EXPECTED)
    assert score.passed
    assert score.result_ok is True
    assert score.mentions_ok is None


def test_wrong_numbers_fail():
    score = score_case(REVENUE, data_outcome(rows=[[7142672.0]]), EXPECTED)
    assert score.result_ok is False
    assert not score.passed


def test_portuguese_answer_fails_on_language_only():
    answer = "A receita total em 2017 foi de R$ 6.155.806,98."
    score = score_case(REVENUE, data_outcome(answer=answer), EXPECTED)
    assert score.lang == "pt"
    assert score.result_ok is True
    assert not score.passed


def test_wrong_route_fails():
    score = score_case(REVENUE, data_outcome(route="docs"), EXPECTED)
    assert score.route_ok is False
    assert not score.passed


@pytest.mark.parametrize(("rows", "expected"), [(None, EXPECTED), (EXPECTED, None)])
def test_missing_agent_table_or_reference_fails(rows, expected):
    score = score_case(REVENUE, data_outcome(rows=rows), expected)
    assert score.result_ok is False


def test_docs_answer_mentions_words_case_insensitive():
    outcome = AgentOutcome(
        answer="AOV is revenue divided by the number of orders.",
        route="docs",
        sql=None,
        table=None,
        sql_attempts=0,
    )
    score = score_case(AOV, outcome, None)
    assert score.mentions_ok is True
    assert score.result_ok is None
    assert score.passed


def test_docs_answer_without_word_fails():
    outcome = AgentOutcome(
        answer="AOV is a sales metric.", route="docs", sql=None, table=None, sql_attempts=0
    )
    score = score_case(AOV, outcome, None)
    assert score.mentions_ok is False
    assert not score.passed
