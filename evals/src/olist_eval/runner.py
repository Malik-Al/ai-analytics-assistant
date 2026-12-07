"""Run golden cases through an agent and score them."""

import time
from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass

from langchain_core.callbacks import get_usage_metadata_callback
from langchain_core.tools import BaseTool
from olist_agent.workflow import call_tool

from olist_eval.cases import GoldenCase
from olist_eval.compare import Row
from olist_eval.extract import AgentOutcome
from olist_eval.score import Score, score_case

# one question in, what the agent did out — the same shape for workflow and ReAct
type Ask = Callable[[str], Awaitable[AgentOutcome]]

NO_OUTCOME = AgentOutcome(answer="", route=None, sql=None, table=None, sql_attempts=0)


@dataclass(frozen=True)
class CaseRun:
    case: GoldenCase
    outcome: AgentOutcome
    expected: list[Row] | None  # rows of the reference SQL
    score: Score
    latency_s: float
    tokens: int  # input + output tokens of all LLM calls in this run
    error: str | None = None  # the agent raised instead of answering
    reference_error: str | None = None  # the reference SQL failed: a bug in the golden set


async def run_reference(sql_tool: BaseTool, sql: str) -> tuple[list[Row] | None, str | None]:
    """Run the reference SQL through the same MCP tool and role as the agent."""
    executed = await call_tool(sql_tool, {"sql": sql})
    if executed.status == "error":
        return None, executed.text
    return executed.artifact["structured_content"]["rows"], None


async def run_case(case: GoldenCase, ask: Ask, sql_tool: BaseTool) -> CaseRun:
    expected, reference_error = None, None
    if case.reference_sql:
        expected, reference_error = await run_reference(sql_tool, case.reference_sql)

    error = None
    start = time.perf_counter()
    # collects usage_metadata of every LLM call made inside the block
    with get_usage_metadata_callback() as usage:
        try:
            outcome = await ask(case.question)
        except Exception as exc:  # one broken case must not stop the whole run
            outcome, error = NO_OUTCOME, f"{type(exc).__name__}: {exc}"
    latency_s = time.perf_counter() - start
    tokens = sum(model["total_tokens"] for model in usage.usage_metadata.values())

    return CaseRun(
        case=case,
        outcome=outcome,
        expected=expected,
        score=score_case(case, outcome, expected),
        latency_s=latency_s,
        tokens=tokens,
        error=error,
        reference_error=reference_error,
    )


async def run_cases(
    cases: Iterable[GoldenCase],
    ask: Ask,
    sql_tool: BaseTool,
    on_result: Callable[[CaseRun], None] | None = None,
) -> list[CaseRun]:
    """One case at a time: the agent shares one MCP server process."""
    runs = []
    for case in cases:
        run = await run_case(case, ask, sql_tool)
        if on_result:
            on_result(run)
        runs.append(run)
    return runs
