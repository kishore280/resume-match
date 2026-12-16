import re
import unicodedata

from .schemas import DimRating, Disagreement, EvidenceCheck, JobSpec, MatchJudgment, ReqMatch

DIMENSIONS = ("experience", "domain", "impact", "stability")
CREDITED = ("demonstrated", "partial")
NEEDS_QUOTES = ("demonstrated", "partial", "mentioned_only")
PUNCTUATION = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-"})


def normalize(s: str) -> str:
    s = unicodedata.normalize("NFKC", s).translate(PUNCTUATION)
    return re.sub(r"\s+", " ", s).strip().lower()


def _has_term(term: str, text: str) -> bool:
    return re.search(rf"(?<!\w){re.escape(normalize(term))}(?!\w)", text) is not None


def _verify(quotes: list[str], text: str) -> tuple[list[str], int]:
    ok = [q for q in quotes if normalize(q) in text]
    return ok, len(quotes) - len(ok)


def _complete_requirements(job: JobSpec, judgment: MatchJudgment, text: str) -> tuple[list[ReqMatch], list[str], int, int]:
    given = {m.req_id: m for m in judgment.req_matches}
    matches, warnings, checked, bad = [], [], 0, 0
    for r in job.requirements:
        m = given.get(r.id)
        if m is None:
            warnings.append(f"No judgment returned for requirement {r.id}. Marked unclear.")
            m = ReqMatch(req_id=r.id, level="unclear", reasoning="The model gave no judgment for this requirement.")
        elif m.level in NEEDS_QUOTES:
            ok, failed = _verify(m.quotes, text)
            checked, bad = checked + len(m.quotes), bad + failed
            if not ok:
                warnings.append(f"Requirement {r.id}: no quote could be verified in the resume. Marked unclear.")
                m = m.model_copy(update={"level": "unclear", "quotes": []})
            else:
                m = m.model_copy(update={"quotes": ok})
        matches.append(m)
    return matches, warnings, checked, bad


def _complete_ratings(judgment: MatchJudgment, text: str) -> tuple[list[DimRating], list[str], int, int]:
    given = {r.dimension: r for r in judgment.ratings}
    ratings, warnings, checked, bad = [], [], 0, 0
    for d in DIMENSIONS:
        r = given.get(d)
        if r is None:
            warnings.append(f"No rating returned for {d}. Scored 0.")
            r = DimRating(dimension=d, rating=0, reasoning="The model gave no rating.")
        elif r.rating > 0:
            ok, failed = _verify(r.quotes, text)
            checked, bad = checked + len(r.quotes), bad + failed
            if not ok:
                warnings.append(f"{d}: no quote could be verified in the resume. Scored 0.")
                r = r.model_copy(update={"rating": 0, "quotes": []})
            else:
                r = r.model_copy(update={"quotes": ok})
        ratings.append(r)
    return ratings, warnings, checked, bad


def _crosscheck(job: JobSpec, matches: list[ReqMatch], text: str) -> list[Disagreement]:
    level = {m.req_id: m.level for m in matches}
    found = []
    for r in job.requirements:
        if not r.keywords:
            continue
        hit = any(_has_term(k, text) for k in r.keywords)
        if level[r.id] in CREDITED and not hit:
            found.append(Disagreement(req_id=r.id, kind="credited_without_keywords"))
        elif level[r.id] == "absent" and hit:
            found.append(Disagreement(req_id=r.id, kind="absent_with_keywords"))
    return found


def check(job: JobSpec, judgment: MatchJudgment, resume: str) -> tuple[MatchJudgment, EvidenceCheck]:
    text = normalize(resume)
    matches, req_warnings, c1, b1 = _complete_requirements(job, judgment, text)
    ratings, dim_warnings, c2, b2 = _complete_ratings(judgment, text)
    disagreements = _crosscheck(job, matches, text)
    by_id = {r.id: r.text for r in job.requirements}
    notes = [
        f"Keyword check disagrees with the model on '{by_id[d.req_id]}' ({d.kind.replace('_', ' ')})."
        for d in disagreements
    ]
    total = c1 + c2
    evidence = EvidenceCheck(
        unverified_ratio=(b1 + b2) / total if total else 0.0,
        disagreements=disagreements,
        warnings=req_warnings + dim_warnings + notes,
    )
    return judgment.model_copy(update={"req_matches": matches, "ratings": ratings}), evidence
