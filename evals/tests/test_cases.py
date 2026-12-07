from pathlib import Path

import pytest
from pydantic import ValidationError

from olist_eval.cases import load_cases

GOLDEN = Path(__file__).parents[1] / "golden" / "cases.yaml"

DATA_CASE = """
- id: revenue_2017
  question: What was the total revenue in 2017?
  lang: en
  route: data
  reference_sql: select 1
"""


def write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "cases.yaml"
    path.write_text(text, encoding="utf-8")
    return path


def test_repo_golden_set_is_valid():
    cases = load_cases(GOLDEN)
    assert cases
    assert {case.route for case in cases} == {"data", "docs"}


def test_loads_a_data_case(tmp_path):
    [case] = load_cases(write(tmp_path, DATA_CASE))
    assert case.id == "revenue_2017"
    assert case.reference_sql == "select 1"
    assert case.tags == ()


def test_data_case_needs_sql(tmp_path):
    text = DATA_CASE.replace("  reference_sql: select 1\n", "")
    with pytest.raises(ValidationError, match="needs reference_sql"):
        load_cases(write(tmp_path, text))


def test_docs_case_must_not_have_sql(tmp_path):
    text = DATA_CASE.replace("route: data", "route: docs")
    with pytest.raises(ValidationError, match="must not have reference_sql"):
        load_cases(write(tmp_path, text))


def test_unknown_field_is_rejected(tmp_path):
    text = DATA_CASE.replace("reference_sql:", "refrence_sql:")
    with pytest.raises(ValidationError, match="refrence_sql"):
        load_cases(write(tmp_path, text))


def test_duplicate_ids_are_rejected(tmp_path):
    with pytest.raises(ValueError, match="duplicate case ids: revenue_2017"):
        load_cases(write(tmp_path, DATA_CASE + DATA_CASE))
