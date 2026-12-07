import json

from olist_eval.cases import GoldenCase
from olist_eval.extract import AgentOutcome
from olist_eval.report import by_tag, summarize, to_markdown, to_records
from olist_eval.runner import CaseRun
from olist_eval.score import score_case
from tests.fakes import ROWS, outcome

REVENUE = GoldenCase(
    id="revenue_2017",
    question="What was the total revenue in 2017?",
    lang="en",
    route="data",
    reference_sql="select sum(price) from fct_order_items",
    tags=("revenue",),
)
CATEGORIES = REVENUE.model_copy(
    update={"id": "top_categories", "question": "Top categories | 2017", "tags": ("fan-out",)}
)
AOV = GoldenCase(
    id="aov", question="What is AOV?", lang="en", route="docs", must_mention=("order",)
)
EN = "Total revenue in 2017 was R$ 6,155,806.98."


def make_run(case: GoldenCase, agent: AgentOutcome, *, latency: float = 2.0, tokens: int = 100):
    expected = ROWS if case.route == "data" else None
    return CaseRun(
        case=case,
        outcome=agent,
        expected=expected,
        score=score_case(case, agent, expected),
        latency_s=latency,
        tokens=tokens,
    )


def runs() -> list[CaseRun]:
    wrong = {"columns": ["revenue"], "rows": [[669450.56]], "truncated": False}
    return [
        make_run(REVENUE, outcome(EN)),
        make_run(CATEGORIES, outcome(EN, table=wrong), latency=4.0),
        make_run(AOV, outcome("AOV is revenue per order.", route="docs", table=None)),
    ]


def test_summarize():
    summary = summarize(runs())

    assert summary["cases"] == 3
    assert summary["passed"] == 2
    assert summary["execution_accuracy"] == 0.5  # data cases only
    assert summary["docs_accuracy"] == 1.0
    assert summary["route_accuracy"] == 1.0
    assert summary["avg_latency_s"] == 8 / 3
    assert summary["total_tokens"] == 300


def test_by_tag():
    assert by_tag(runs()) == {"fan-out": 0.0, "revenue": 1.0}


def test_records_are_json_ready():
    records = json.loads(json.dumps(to_records(runs())))

    assert records[1]["case"]["id"] == "top_categories"
    assert records[1]["score"]["passed"] is False
    assert records[1]["outcome"]["table"]["rows"] == [[669450.56]]
    assert records[1]["expected"] == ROWS


def test_markdown_shows_metrics_and_failures():
    text = to_markdown(runs(), title="Eval — workflow")

    assert text.startswith("# Eval — workflow\n")
    assert "| Passed | 2 / 3 (67%) |" in text
    assert "| Execution accuracy (data) | 50% |" in text
    assert "### top_categories" in text
    assert "### revenue_2017" not in text  # only failed cases are explained
    assert "Top categories \\| 2017" in text  # a pipe must not break the table
    assert "select sum(price) from fct_order_items" in text
    assert "Agent rows: `[[669450.56]]`" in text


def test_markdown_without_failures_has_no_failures_section():
    text = to_markdown([make_run(REVENUE, outcome(EN))], title="ok")
    assert "## Failures" not in text
