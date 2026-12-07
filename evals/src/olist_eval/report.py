"""Eval report: summary metrics + per-case table (markdown) and full records (JSON)."""

from collections import defaultdict
from dataclasses import asdict
from statistics import mean

from olist_eval.runner import CaseRun

PREVIEW_ROWS = 5


def _rate(values: list[bool]) -> float | None:
    return sum(values) / len(values) if values else None


def summarize(runs: list[CaseRun]) -> dict:
    data = [r for r in runs if r.case.route == "data"]
    docs = [r for r in runs if r.case.route == "docs"]
    return {
        "cases": len(runs),
        "passed": sum(r.score.passed for r in runs),
        "pass_rate": _rate([r.score.passed for r in runs]),
        "execution_accuracy": _rate([bool(r.score.result_ok) for r in data]),
        "docs_accuracy": _rate([bool(r.score.mentions_ok) for r in docs]),
        "route_accuracy": _rate([r.score.route_ok for r in runs]),
        "language_accuracy": _rate([r.score.lang_ok for r in runs]),
        "avg_sql_attempts": mean(r.outcome.sql_attempts for r in data) if data else None,
        "avg_latency_s": mean(r.latency_s for r in runs) if runs else None,
        "total_tokens": sum(r.tokens for r in runs),
        "errors": sum(r.error is not None for r in runs),
        "reference_errors": sum(r.reference_error is not None for r in runs),
    }


def by_tag(runs: list[CaseRun]) -> dict[str, float]:
    passed: dict[str, list[bool]] = defaultdict(list)
    for run in runs:
        for tag in run.case.tags:
            passed[tag].append(run.score.passed)
    return {tag: _rate(values) for tag, values in sorted(passed.items())}


def to_records(runs: list[CaseRun]) -> list[dict]:
    """Everything about every run, for results.json."""
    return [
        {
            "case": run.case.model_dump(),
            "outcome": asdict(run.outcome),
            "expected": run.expected,
            "score": {**asdict(run.score), "passed": run.score.passed},
            "latency_s": round(run.latency_s, 2),
            "tokens": run.tokens,
            "error": run.error,
            "reference_error": run.reference_error,
        }
        for run in runs
    ]


def _pct(value: float | None) -> str:
    return "—" if value is None else f"{value:.0%}"


def _mark(ok: bool | None) -> str:
    return "—" if ok is None else ("✅" if ok else "❌")


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def to_markdown(runs: list[CaseRun], *, title: str) -> str:
    s = summarize(runs)
    lines = [
        f"# {title}",
        "",
        "| Metric | Value |",
        "|---|---|",
        f"| Passed | {s['passed']} / {s['cases']} ({_pct(s['pass_rate'])}) |",
        f"| Execution accuracy (data) | {_pct(s['execution_accuracy'])} |",
        f"| Docs accuracy (must_mention) | {_pct(s['docs_accuracy'])} |",
        f"| Route accuracy | {_pct(s['route_accuracy'])} |",
        f"| Language accuracy | {_pct(s['language_accuracy'])} |",
        f"| Avg SQL attempts (data) | {s['avg_sql_attempts'] or 0:.2f} |",
        f"| Avg latency | {s['avg_latency_s'] or 0:.1f} s |",
        f"| Total tokens | {s['total_tokens']:,} |",
        f"| Agent errors / reference errors | {s['errors']} / {s['reference_errors']} |",
        "",
        "## By tag",
        "",
        "| Tag | Pass rate |",
        "|---|---|",
        *(f"| {tag} | {_pct(rate)} |" for tag, rate in by_tag(runs).items()),
        "",
        "## Cases",
        "",
        "| Case | Pass | Route | Lang | Result | SQL tries | Latency | Tokens |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for run in runs:
        sc = run.score
        content = sc.result_ok if sc.result_ok is not None else sc.mentions_ok
        lines.append(
            f"| {run.case.id} | {_mark(sc.passed)} | {_mark(sc.route_ok)} "
            f"| {_mark(sc.lang_ok)} {sc.lang or ''} | {_mark(content)} "
            f"| {run.outcome.sql_attempts} | {run.latency_s:.1f} s | {run.tokens:,} |"
        )

    failed = [run for run in runs if not run.score.passed]
    if failed:
        lines += ["", "## Failures"]
    for run in failed:
        lines += ["", f"### {run.case.id}", "", f"**Question:** {_cell(run.case.question)}", ""]
        if run.error:
            lines += [f"**Agent error:** `{_cell(run.error)}`", ""]
        if run.reference_error:
            lines += [f"**Reference error:** `{_cell(run.reference_error)}`", ""]
        lines += [f"**Answer:** {_cell(run.outcome.answer) or '—'}", ""]
        if run.case.reference_sql:
            agent_rows = run.outcome.table["rows"] if run.outcome.table else None
            lines += [
                "Agent SQL:",
                "```sql",
                (run.outcome.sql or "—").strip(),
                "```",
                "Reference SQL:",
                "```sql",
                run.case.reference_sql.strip(),
                "```",
                f"Agent rows: `{agent_rows[:PREVIEW_ROWS] if agent_rows else None}`",
                "",
                f"Expected rows: `{run.expected[:PREVIEW_ROWS] if run.expected else None}`",
            ]
    return "\n".join(lines) + "\n"
