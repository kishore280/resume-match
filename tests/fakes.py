from pathlib import Path

from matcher.domain.schemas import JobSpec, MatchJudgment, Profile

FIX = Path(__file__).parent.parent / "fixtures"
MODELS = {"fast": "m-fast", "strong": "m-strong"}
QUOTE = "Built an evaluation harness with 400 labeled tickets"

JOB = {
    "title": "AI Engineer",
    "requirements": [
        {"id": "r1", "text": "Shipped LLM apps", "kind": "must", "keywords": ["LLM", "agent"]},
        {"id": "r2", "text": "Evaluates LLM output", "kind": "must", "keywords": ["evaluation"]},
        {"id": "r3", "text": "Workflow orchestration", "kind": "nice", "keywords": ["LangGraph", "Airflow", "Temporal"]},
    ],
}
PROFILE = {"parse_confidence": 0.9}


def read(name: str) -> str:
    return (FIX / name).read_text(encoding="utf-8")


def judgment(levels, quotes, rating=3) -> dict:
    return {
        "req_matches": [
            {"req_id": f"r{i + 1}", "level": lv, "quotes": quotes if lv not in ("absent", "unclear") else [], "reasoning": "x"}
            for i, lv in enumerate(levels)
        ],
        "ratings": [
            {"dimension": d, "rating": rating, "quotes": quotes, "reasoning": "x"}
            for d in ("experience", "domain", "impact", "stability")
        ],
        "concerns": [],
        "questions": [
            {"target": "r1", "question": "Walk me through the agent you shipped.", "strong_answer_shows": "specific failures and fixes"}
        ],
    }


class FakeExtract:
    def __init__(self, match_reply: dict):
        self.match_reply, self.prompts = match_reply, []

    def __call__(self, schema, system, user, model):
        self.prompts.append(user)
        data = {JobSpec: JOB, Profile: PROFILE, MatchJudgment: self.match_reply}[schema]
        return schema.model_validate(data)
