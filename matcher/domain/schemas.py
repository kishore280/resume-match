from typing import Literal

from pydantic import BaseModel, Field

Level = Literal["demonstrated", "partial", "mentioned_only", "absent", "unclear"]
Label = Literal["shortlist", "human_review", "hold", "reject"]
Dimension = Literal["experience", "domain", "impact", "stability"]


class Requirement(BaseModel):
    id: str
    text: str
    kind: Literal["must", "nice"]
    hard_constraint: bool = False
    evidence_expected: str = ""
    keywords: list[str] = []


class JobSpec(BaseModel):
    title: str
    seniority: str = ""
    scope: str = ""
    requirements: list[Requirement]


class Fact(BaseModel):
    text: str
    quote: str
    confidence: float = Field(ge=0, le=1)


class Role(BaseModel):
    title: str
    org: str = ""
    start: str = ""
    end: str = ""
    bullets: list[str] = []


class Profile(BaseModel):
    skills: list[Fact] = []
    experience: list[Role] = []
    projects: list[Fact] = []
    education: list[Fact] = []
    achievements: list[Fact] = []
    parse_confidence: float = Field(ge=0, le=1)


class ReqMatch(BaseModel):
    req_id: str
    level: Level
    quotes: list[str] = []
    reasoning: str


class DimRating(BaseModel):
    dimension: Dimension
    rating: int = Field(ge=0, le=4)
    quotes: list[str] = []
    reasoning: str


class Question(BaseModel):
    target: str
    question: str
    strong_answer_shows: str


class MatchJudgment(BaseModel):
    req_matches: list[ReqMatch]
    ratings: list[DimRating]
    concerns: list[str] = []
    questions: list[Question] = Field(min_length=1)


class ComponentScore(BaseModel):
    points: float
    max: float
    why: str


class ScoreCard(BaseModel):
    components: dict[str, ComponentScore]
    total: int


class Decision(BaseModel):
    label: Label
    reasons: list[str]


class Disagreement(BaseModel):
    """The model's level and a plain keyword search point in opposite directions."""

    req_id: str
    kind: Literal["credited_without_keywords", "absent_with_keywords"]


class EvidenceCheck(BaseModel):
    unverified_ratio: float
    disagreements: list[Disagreement]
    warnings: list[str]


StepName = Literal["read", "redact", "parse_jd", "parse_resume", "judge", "verify", "score"]


class Step(BaseModel):
    name: StepName
    state: Literal["running", "done", "failed"]
    detail: str = ""
    seconds: float | None = None


class Report(BaseModel):
    job: JobSpec
    profile: Profile
    judgment: MatchJudgment
    scorecard: ScoreCard
    evidence: EvidenceCheck
    decision: Decision
    redacted_resume: str
    models: dict[str, str]
