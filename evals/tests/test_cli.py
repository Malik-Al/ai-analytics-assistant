import json

import pytest

from olist_eval.cases import load_cases
from olist_eval.cli import DEFAULT_CASES, main, print_run, select_cases, write_report
from olist_eval.runner import CaseRun
from olist_eval.score import score_case
from tests.fakes import ROWS, outcome

CASES = load_cases(DEFAULT_CASES)


def revenue_run() -> CaseRun:
    case = next(c for c in CASES if c.id == "revenue_2017")
    agent = outcome("Total revenue in 2017 was R$ 6,155,806.98.")
    return CaseRun(case, agent, ROWS, score_case(case, agent, ROWS), latency_s=2.5, tokens=1234)


def test_select_all_cases_by_default():
    assert select_cases(CASES, None) == CASES


def test_select_only_given_ids():
    assert [c.id for c in select_cases(CASES, ["revenue_2017"])] == ["revenue_2017"]


def test_unknown_id_stops_before_any_run():
    with pytest.raises(SystemExit, match="Unknown case ids: nope"):
        main(["--only", "nope"])


def test_print_run(capsys):
    print_run(revenue_run())
    line = capsys.readouterr().out
    assert line.startswith("PASS  revenue_2017")
    assert "2.5 s" in line
    assert "1,234 tokens" in line


def test_write_report_writes_markdown_and_json(tmp_path):
    md = write_report([revenue_run()], mode="react", model="gpt-4o-mini", out_dir=tmp_path / "r")

    assert md.parent == tmp_path / "r"
    assert md.name.endswith("-react.md")
    assert md.read_text(encoding="utf-8").startswith("# Eval: react · gpt-4o-mini · ")
    payload = json.loads(md.with_suffix(".json").read_text(encoding="utf-8"))
    assert payload["mode"] == "react"
    assert payload["summary"]["passed"] == 1
    assert payload["runs"][0]["case"]["id"] == "revenue_2017"
