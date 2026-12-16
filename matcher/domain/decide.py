from .schemas import Decision, EvidenceCheck, JobSpec, MatchJudgment, Profile, ScoreCard

SHORTLIST_MIN = 75
HOLD_MIN = 50
MAX_UNVERIFIED = 0.2
MAX_DISAGREEMENT = 0.34
MIN_PARSE_CONFIDENCE = 0.5


def decide(
    job: JobSpec, profile: Profile, judgment: MatchJudgment, card: ScoreCard, evidence: EvidenceCheck
) -> Decision:
    level = {m.req_id: m.level for m in judgment.req_matches}
    musts = [r for r in job.requirements if r.kind == "must"]

    if not musts:
        return Decision(label="human_review", reasons=["The JD has no must-have requirements. Add them and rerun."])

    doubts = [
        f"Hard requirement not shown in the resume: {r.text}. Confirm with the candidate."
        for r in job.requirements
        if r.hard_constraint and level[r.id] == "absent"
    ]
    unclear = [r.text for r in musts if level[r.id] == "unclear"]
    if unclear:
        doubts.append(f"Unclear evidence for must-have: {'; '.join(unclear)}")
    if evidence.unverified_ratio > MAX_UNVERIFIED:
        doubts.append(f"{evidence.unverified_ratio:.0%} of quoted evidence could not be found in the resume.")
    disagreement = len(evidence.disagreements) / len(job.requirements)
    if disagreement > MAX_DISAGREEMENT:
        doubts.append(f"A plain keyword search disagrees with the model on {disagreement:.0%} of requirements.")
    if profile.parse_confidence < MIN_PARSE_CONFIDENCE:
        doubts.append("The resume text was hard to read, so extraction confidence is low.")
    if doubts:
        return Decision(label="human_review", reasons=doubts)

    missing = [r.text for r in musts if level[r.id] in ("absent", "mentioned_only")]
    if card.total >= SHORTLIST_MIN and not missing:
        return Decision(label="shortlist", reasons=[f"Score {card.total}. Every must-have has at least partial evidence."])
    if card.total >= HOLD_MIN:
        why = f"Score {card.total}."
        return Decision(label="hold", reasons=[why] + ([f"Gaps in must-haves: {'; '.join(missing)}"] if missing else []))
    return Decision(
        label="reject",
        reasons=[f"Score {card.total}."] + ([f"Missing must-haves: {'; '.join(missing)}"] if missing else []),
    )
