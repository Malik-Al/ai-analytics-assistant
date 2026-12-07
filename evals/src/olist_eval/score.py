"""Score one agent run against its golden case."""

from dataclasses import dataclass
from functools import cache

from lingua import Language, LanguageDetector, LanguageDetectorBuilder

from olist_eval.cases import GoldenCase
from olist_eval.compare import Row, same_result
from olist_eval.extract import AgentOutcome


@cache
def _detector() -> LanguageDetector:
    # only the languages we can meet: question languages + Portuguese (the data is Brazilian)
    return LanguageDetectorBuilder.from_languages(
        Language.ENGLISH, Language.RUSSIAN, Language.PORTUGUESE
    ).build()


def detect_lang(text: str) -> str | None:
    """ISO 639-1 code ("en", "ru", "pt") or None for empty / undetectable text."""
    language = _detector().detect_language_of(text)
    return language.iso_code_639_1.name.lower() if language else None


@dataclass(frozen=True)
class Score:
    route_ok: bool
    lang: str | None  # detected language of the answer
    lang_ok: bool
    result_ok: bool | None  # data cases: execution accuracy; None for docs
    mentions_ok: bool | None  # docs cases: must_mention found; None for data

    @property
    def passed(self) -> bool:
        content_ok = self.result_ok if self.result_ok is not None else self.mentions_ok
        return self.route_ok and self.lang_ok and bool(content_ok)


def score_case(case: GoldenCase, outcome: AgentOutcome, expected: list[Row] | None) -> Score:
    """expected: rows of the reference SQL (data cases only)."""
    lang = detect_lang(outcome.answer)
    result_ok = mentions_ok = None
    if case.route == "data":
        result_ok = (
            expected is not None
            and outcome.table is not None
            and same_result(expected, outcome.table["rows"])
        )
    else:
        answer = outcome.answer.lower()
        mentions_ok = all(word.lower() in answer for word in case.must_mention)
    return Score(
        route_ok=outcome.route == case.route,
        lang=lang,
        lang_ok=lang == case.lang,
        result_ok=result_ok,
        mentions_ok=mentions_ok,
    )
