import pytest
from pydantic import ValidationError
from fakes import MODELS, JOB, QUOTE, FakeExtract, judgment, read
from matcher.audit import counterfactual
from matcher.domain.decide import decide
from matcher.domain.evidence import check, normalize
from matcher.domain.report import to_markdown
from matcher.domain.schemas import EvidenceCheck, JobSpec, MatchJudgment, Profile
from matcher.domain.score import score
from matcher.adapters.llm import LLMError
from matcher.pipeline import run

JD = read("jd_ai_engineer.txt")
STRONG = read("resume_strong_a.txt")
ALL_DEMONSTRATED = ["demonstrated", "demonstrated", "demonstrated"]


def test_no_personal_detail_reaches_any_model_call():
    extract = FakeExtract(judgment(["demonstrated", "demonstrated", "absent"], [QUOTE]))
    run(JD, STRONG, extract, MODELS)
    sent = "\n".join(extract.prompts)
    for leaked in ("Priya", "Raman", "@example", "98765", "Female", "1997"):
        assert leaked not in sent


def test_report_carries_what_the_model_saw():
    r = run(JD, STRONG, FakeExtract(judgment(ALL_DEMONSTRATED, [QUOTE])), MODELS)
    assert "[NAME]" in r.redacted_resume and "Priya" not in r.redacted_resume


def test_score_arithmetic():
    job = JobSpec.model_validate(JOB)
    card = score(job, MatchJudgment.model_validate(judgment(["demonstrated", "partial", "absent"], ["q"], rating=4)))
    c = card.components
    assert c["must_have"].points == 24.0  # 30 * (1.0 + 0.6) / 2
    assert c["nice_to_have"].points == 0
    assert c["experience"].points == 25
    assert card.total == 84  # 24 + 0 + 25 + 15 + 15 + 5 of a possible 100


def test_strong_candidate_is_shortlisted():
    r = run(JD, STRONG, FakeExtract(judgment(ALL_DEMONSTRATED, [QUOTE], rating=4)), MODELS)
    assert r.decision.label == "shortlist" and r.scorecard.total == 100


def test_keyword_only_skills_are_not_shortlisted():
    quote = "LLM, LangChain, LangGraph, RAG, agents, tool calling"
    extract = FakeExtract(judgment(["mentioned_only"] * 3, [quote], rating=1))
    r = run(JD, read("resume_stuffer.txt"), extract, MODELS)
    assert r.decision.label == "reject" and r.scorecard.total < 50


def test_fabricated_quote_is_downgraded_and_sent_to_human():
    extract = FakeExtract(judgment(ALL_DEMONSTRATED, ["Led a team of 50 agents at Google"], rating=4))
    r = run(JD, STRONG, extract, MODELS)
    assert all(m.level == "unclear" for m in r.judgment.req_matches)
    assert r.decision.label == "human_review"
    assert r.evidence.warnings


def test_missing_requirement_judgment_is_marked_unclear():
    r = run(JD, STRONG, FakeExtract(judgment(["demonstrated"], [QUOTE])), MODELS)
    assert {m.req_id: m.level for m in r.judgment.req_matches}["r2"] == "unclear"


def _decide_with_location_gate(skill_levels: list[str]):
    job = JobSpec.model_validate(
        {
            "title": "t",
            "requirements": [
                {"id": "r1", "text": "Based in Pune", "kind": "must", "hard_constraint": True},
                {"id": "r2", "text": "Python", "kind": "must"},
                {"id": "r3", "text": "Evaluation", "kind": "must"},
            ],
        }
    )
    strong = skill_levels[0] == "demonstrated"
    j = MatchJudgment.model_validate(judgment(["absent", *skill_levels], [QUOTE], rating=4 if strong else 0))
    clean = EvidenceCheck(unverified_ratio=0, disagreements=[], warnings=[])
    return job, j, decide(job, Profile(parse_confidence=1), j, score(job, j), clean)


def test_a_fact_the_resume_does_not_state_is_a_note_and_does_not_block_a_shortlist():
    _, _, d = _decide_with_location_gate(["demonstrated", "demonstrated"])
    assert d.label == "shortlist"
    assert any("Confirm before the interview: Based in Pune" in r for r in d.reasons)


def test_a_fact_the_resume_does_not_state_does_not_save_a_candidate_who_fails_on_the_score():
    _, _, d = _decide_with_location_gate(["absent", "absent"])
    assert d.label == "reject"


def test_hard_constraints_are_not_scored_as_skill_evidence():
    job, j, _ = _decide_with_location_gate(["demonstrated", "demonstrated"])
    assert score(job, j).components["must_have"].points == 30.0


def test_quotes_match_through_typography_and_whitespace():
    assert normalize("shipped “agents” — in  prod") == normalize('shipped "agents" - in\nprod')


def _check(levels, resume):
    job = JobSpec.model_validate(JOB)
    _, ev = check(job, MatchJudgment.model_validate(judgment(levels, [QUOTE])), resume)
    return [(d.req_id, d.kind) for d in ev.disagreements]


def test_keyword_check_flags_credit_without_any_keyword():
    resume = "Led a team of 4 building Android camera apps. " + QUOTE + ". Used evaluation sets."
    assert _check(ALL_DEMONSTRATED, resume) == [("r1", "credited_without_keywords"), ("r3", "credited_without_keywords")]


def test_keyword_check_flags_absent_despite_keyword():
    assert _check(["absent"] * 3, "Shipped an LLM product. " + QUOTE) == [
        ("r1", "absent_with_keywords"),
        ("r2", "absent_with_keywords"),
    ]


def test_many_keyword_disagreements_send_the_case_to_human_review():
    extract = FakeExtract(judgment(ALL_DEMONSTRATED, ["Led a team of 4 building the Android camera app"], rating=4))
    r = run(JD, read("resume_wrong_domain.txt"), extract, MODELS)
    assert r.decision.label == "human_review"
    assert any("keyword" in x for x in r.decision.reasons)


def test_markdown_report_shows_evidence_and_models():
    md = to_markdown(run(JD, STRONG, FakeExtract(judgment(["demonstrated", "partial", "absent"], [QUOTE])), MODELS))
    assert QUOTE in md and "m-strong" in md and "Decision support only" in md


def test_fairness_audit_compares_swapped_identities():
    swapped = read("resume_strong_b_swapped.txt")
    result = counterfactual(JD, STRONG, swapped, FakeExtract(judgment(ALL_DEMONSTRATED, [QUOTE], rating=4)), MODELS, runs=2)
    assert result.passed and result.gap == 0


def test_steps_are_reported_in_order_with_details_and_timing():
    steps = []
    run(JD, STRONG, FakeExtract(judgment(ALL_DEMONSTRATED, [QUOTE], rating=4)), MODELS, on_step=steps.append)
    done = [s for s in steps if s.state == "done"]
    assert [s.name for s in done if s.name not in ("parse_jd", "parse_resume")] == ["redact", "judge", "verify", "score"]
    by_name = {s.name: s for s in done}
    assert "Removed" in by_name["redact"].detail and "pronoun" in by_name["redact"].detail
    assert by_name["parse_jd"].detail == "3 requirements (2 must, 1 nice)"
    assert by_name["score"].detail == "100 out of 100, shortlist"
    assert all(s.seconds is not None for s in done)


def test_a_failing_step_is_reported_as_failed_before_the_error_propagates():
    steps = []

    def broken(schema, system, user, model):
        raise LLMError("The model is rate-limited.")

    with pytest.raises(LLMError):
        run(JD, STRONG, broken, MODELS, on_step=steps.append)
    failed = [s for s in steps if s.state == "failed"]
    assert {s.name for s in failed} == {"parse_jd", "parse_resume"} and failed[0].detail == "The model is rate-limited."


def test_a_judgment_without_interview_questions_is_rejected():
    reply = judgment(ALL_DEMONSTRATED, [QUOTE]) | {"questions": []}
    with pytest.raises(ValidationError):
        MatchJudgment.model_validate(reply)
