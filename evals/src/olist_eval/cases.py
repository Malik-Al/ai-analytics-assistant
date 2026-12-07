"""Golden set: questions with the expected route, language and reference SQL."""

from pathlib import Path
from typing import Literal, Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, model_validator


class GoldenCase(BaseModel):
    """One evaluation case. The expected result is the reference SQL, not a stored number."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(pattern=r"^[a-z0-9_]+$")
    question: str = Field(min_length=1)
    lang: Literal["en", "ru"]
    route: Literal["data", "docs"]
    reference_sql: str | None = None
    must_mention: tuple[str, ...] = ()
    tags: tuple[str, ...] = ()

    @model_validator(mode="after")
    def _sql_matches_route(self) -> Self:
        if self.route == "data" and not self.reference_sql:
            raise ValueError(f"{self.id}: data case needs reference_sql")
        if self.route == "docs" and self.reference_sql:
            raise ValueError(f"{self.id}: docs case must not have reference_sql")
        return self


_CASES = TypeAdapter(list[GoldenCase])


def load_cases(path: Path) -> list[GoldenCase]:
    """Read and validate the golden set; fail fast on a bad file."""
    cases = _CASES.validate_python(yaml.safe_load(path.read_text(encoding="utf-8")))
    ids = [case.id for case in cases]
    duplicates = sorted({i for i in ids if ids.count(i) > 1})
    if duplicates:
        raise ValueError(f"duplicate case ids: {', '.join(duplicates)}")
    return cases
