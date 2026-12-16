from .schemas import ComponentScore, JobSpec, Level, MatchJudgment, ScoreCard

WEIGHTS = {"must_have": 30, "experience": 25, "domain": 15, "impact": 15, "nice_to_have": 10, "stability": 5}

CREDIT: dict[Level, float] = {
    "demonstrated": 1.0,
    "partial": 0.6,
    "unclear": 0.3,
    "mentioned_only": 0.2,
    "absent": 0.0,
}


def _requirement_component(job: JobSpec, judgment: MatchJudgment, kind: str, weight: int) -> ComponentScore:
    ids = [r.id for r in job.requirements if r.kind == kind and not r.hard_constraint]
    if not ids:
        return ComponentScore(points=0, max=0, why=f"The JD has no {kind}-have requirements.")
    level = {m.req_id: m.level for m in judgment.req_matches}
    credits = [CREDIT[level[i]] for i in ids]
    counts = {lv: sum(level[i] == lv for i in ids) for lv in CREDIT}
    shown = ", ".join(f"{n} {lv}" for lv, n in counts.items() if n)
    return ComponentScore(points=round(weight * sum(credits) / len(ids), 1), max=weight, why=shown)


def _dimension_component(judgment: MatchJudgment, dim: str, weight: int) -> ComponentScore:
    rating = next(r.rating for r in judgment.ratings if r.dimension == dim)
    return ComponentScore(points=round(weight * rating / 4, 1), max=weight, why=f"rated {rating} of 4")


def score(job: JobSpec, judgment: MatchJudgment) -> ScoreCard:
    """Expects `judgment` to cover every requirement id and all four dimensions (match.py guarantees it)."""
    parts = {
        "must_have": _requirement_component(job, judgment, "must", WEIGHTS["must_have"]),
        "nice_to_have": _requirement_component(job, judgment, "nice", WEIGHTS["nice_to_have"]),
        **{d: _dimension_component(judgment, d, WEIGHTS[d]) for d in ("experience", "domain", "impact", "stability")},
    }
    possible = sum(p.max for p in parts.values())
    total = round(100 * sum(p.points for p in parts.values()) / possible) if possible else 0
    return ScoreCard(components=parts, total=total)
