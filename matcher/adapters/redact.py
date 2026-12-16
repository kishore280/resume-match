"""Blind the resume before any model sees it, using Presidio.

Name detection (NER) runs on the header block only. On a whole tech resume the small spaCy model
mislabels skills such as "RAG", "Docker" and "GPT-4" as people, which would delete evidence.
"""

import re
from collections import Counter
from dataclasses import dataclass
from functools import cache

from presidio_analyzer import AnalyzerEngine, Pattern, PatternRecognizer
from presidio_analyzer.nlp_engine import NlpEngineProvider
from presidio_anonymizer import AnonymizerEngine
from presidio_anonymizer.entities import OperatorConfig

HEADER_LINES = 5
PRONOUNS = ["he", "she", "him", "her", "hers", "his", "himself", "herself"]
PERSONAL_LABELS = (
    r"date of birth|dob|d\.o\.b|birth\s*date|age|gender|sex|marital status|religion|caste|community|"
    r"nationality|father'?s? name|mother'?s? name|spouse|photo|passport|address"
)

TOKENS = {
    "CANDIDATE_NAME": "[NAME]",
    "EMAIL_ADDRESS": "[EMAIL]",
    "PHONE_NUMBER": "[PHONE]",
    "LINK": "[LINK]",
    "PRONOUN": "[PRONOUN]",
    "GENDER": "[GENDER]",
    "TITLE": "[TITLE]",
}
NOUNS = {
    "CANDIDATE_NAME": "name",
    "EMAIL_ADDRESS": "email",
    "PHONE_NUMBER": "phone number",
    "LINK": "link",
    "PRONOUN": "pronoun",
    "GENDER": "gender word",
    "TITLE": "title",
    "PERSONAL_DETAIL": "personal detail line",
}
OPERATORS = {e: OperatorConfig("replace", {"new_value": t}) for e, t in TOKENS.items()} | {
    "PERSONAL_DETAIL": OperatorConfig("redact")
}


@cache
def _engines() -> tuple[AnalyzerEngine, AnonymizerEngine]:
    nlp = NlpEngineProvider(
        nlp_configuration={"nlp_engine_name": "spacy", "models": [{"lang_code": "en", "model_name": "en_core_web_sm"}]}
    ).create_engine()
    analyzer = AnalyzerEngine(nlp_engine=nlp, supported_languages=["en"])
    for recognizer in (
        PatternRecognizer("LINK", patterns=[Pattern("link", r"(?:https?://|www\.)\S+|\b(?:linkedin|github|gitlab)\.com/\S+", 0.9)]),
        PatternRecognizer("PRONOUN", deny_list=PRONOUNS),
        PatternRecognizer("GENDER", deny_list=["male", "female"]),
        # case-sensitive, so "MS in Computer Science" survives
        PatternRecognizer("TITLE", patterns=[Pattern("title", r"\b(?:Mr|Mrs|Ms)\.(?=\s)", 0.9)], global_regex_flags=re.DOTALL),
        PatternRecognizer(
            "PERSONAL_DETAIL",
            patterns=[Pattern("labelled line", rf"^[ \t]*(?:{PERSONAL_LABELS})\b.*$", 0.95)],
            global_regex_flags=re.IGNORECASE | re.MULTILINE,
        ),
    ):
        analyzer.registry.add_recognizer(recognizer)
    return analyzer, AnonymizerEngine()


def _candidate_names(analyzer: AnalyzerEngine, text: str, given: str | None) -> list[str]:
    lines = [ln for ln in text.splitlines() if ln.strip()][:HEADER_LINES]
    header = "\n".join(lines)
    found = [header[r.start : r.end] for r in analyzer.analyze(text=header, language="en", entities=["PERSON"])]
    words = [w for span in [*found, given or ""] for w in span.split() if w.isalpha() and len(w) > 1]
    return list(dict.fromkeys(words))


@dataclass(frozen=True)
class Redacted:
    text: str
    removed: Counter[str]

    def summary(self) -> str:
        parts = [f"{n} {NOUNS[entity]}{'' if n == 1 else 's'}" for entity, n in self.removed.most_common()]
        return "Removed " + ", ".join(parts) if parts else "Nothing to remove"


def redact(text: str, name: str | None = None) -> Redacted:
    analyzer, anonymizer = _engines()
    names = _candidate_names(analyzer, text, name)
    name_entity = ["CANDIDATE_NAME"] if names else []
    results = analyzer.analyze(
        text=text,
        language="en",
        entities=[*(e for e in TOKENS if e != "CANDIDATE_NAME"), "PERSONAL_DETAIL", *name_entity],
        ad_hoc_recognizers=[PatternRecognizer("CANDIDATE_NAME", deny_list=names)] if names else None,
    )
    out = anonymizer.anonymize(text=text, analyzer_results=results, operators=OPERATORS)
    return Redacted(
        text=re.sub(r"\n{3,}", "\n\n", out.text).strip(),
        removed=Counter(item.entity_type for item in out.items),
    )
