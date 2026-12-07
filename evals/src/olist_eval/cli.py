"""Command line entrypoint: olist-eval [--mode workflow|react|both] [--only ID ...]."""

import argparse
import asyncio
import json
from datetime import datetime
from pathlib import Path

from langchain_openai import ChatOpenAI
from olist_agent.config import Settings, get_settings
from olist_agent.mcp_tools import open_mcp_tools

from olist_eval.agents import Mode, build_ask
from olist_eval.cases import GoldenCase, load_cases
from olist_eval.extract import SQL_TOOL
from olist_eval.report import summarize, to_markdown, to_records
from olist_eval.runner import CaseRun, run_cases

EVALS_DIR = Path(__file__).resolve().parents[2]  # src/olist_eval/cli.py -> evals/
DEFAULT_CASES = EVALS_DIR / "golden" / "cases.yaml"
DEFAULT_OUT = EVALS_DIR / "reports"


def select_cases(cases: list[GoldenCase], only: list[str] | None) -> list[GoldenCase]:
    if not only:
        return cases
    unknown = set(only) - {case.id for case in cases}
    if unknown:
        raise SystemExit(f"Unknown case ids: {', '.join(sorted(unknown))}")
    return [case for case in cases if case.id in only]


def print_run(run: CaseRun) -> None:
    mark = "PASS" if run.score.passed else "FAIL"
    print(f"{mark}  {run.case.id:<30} {run.latency_s:5.1f} s {run.tokens:>8,} tokens", flush=True)


def write_report(runs: list[CaseRun], *, mode: str, model: str, out_dir: Path) -> Path:
    """<timestamp>-<mode>.md for reading, .json with every detail; returns the .md path."""
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    md, js = out_dir / f"{stamp}-{mode}.md", out_dir / f"{stamp}-{mode}.json"
    md.write_text(to_markdown(runs, title=f"Eval: {mode} · {model} · {stamp}"), encoding="utf-8")
    payload = {"mode": mode, "model": model, "summary": summarize(runs), "runs": to_records(runs)}
    js.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return md


async def run(
    cases: list[GoldenCase], modes: list[Mode], settings: Settings, out_dir: Path
) -> None:
    """Composition root: one LLM and one MCP session for all modes and cases."""
    model = ChatOpenAI(model=settings.agent_model, temperature=0)
    async with open_mcp_tools(settings) as tools:
        sql_tool = next(tool for tool in tools if tool.name == SQL_TOOL)
        for mode in modes:
            print(f"\n== {mode}: {len(cases)} cases ==", flush=True)
            ask = build_ask(mode, model, tools, max_steps=settings.agent_max_steps)
            runs = await run_cases(cases, ask, sql_tool, on_result=print_run)
            report = write_report(runs, mode=mode, model=settings.agent_model, out_dir=out_dir)
            summary = summarize(runs)
            print(f"passed {summary['passed']}/{summary['cases']} -> {report}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="olist-eval", description="Run the golden set through olist-agent and score it."
    )
    parser.add_argument("--mode", choices=["workflow", "react", "both"], default="workflow")
    parser.add_argument("--only", nargs="+", metavar="ID", help="run only these case ids")
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="report directory")
    args = parser.parse_args(argv)

    cases = select_cases(load_cases(args.cases), args.only)
    modes: list[Mode] = ["workflow", "react"] if args.mode == "both" else [args.mode]
    asyncio.run(run(cases, modes, get_settings(), args.out))
