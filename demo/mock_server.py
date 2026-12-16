"""The real app with canned model replies, for recording the demo video.

Redaction, quote checking, scoring, the API and the UI are the real code. Only the model's answers are pre-written,
based on a real run, and delayed to look like real model time.
"""

import sys
import time
from pathlib import Path

import uvicorn

sys.path.insert(0, str(Path(__file__).parent.parent))

from matcher.api import app, llm_config  # noqa: E402
from matcher.domain.schemas import JobSpec, MatchJudgment, Profile  # noqa: E402

PORT = 8010

Q = {
    "agent": "Designed and shipped a multi-step shipment-exception agent using tool calling and LangGraph; it now resolves 38% of exception tickets without human help.",
    "eval": "Built an evaluation harness with 400 labeled tickets and regression checks in CI; caught 6 prompt regressions before release.",
    "cost": "Cut LLM cost per ticket by 45% by routing simple cases to a smaller model and caching retrieval results.",
    "backend": "Owned the Python FastAPI service, a Postgres schema and a Redis queue; added tracing with OpenTelemetry.",
    "apis": "Built REST APIs in Python and Postgres for a reporting product used by 120 customers.",
    "celery": "Introduced background job processing with Celery, reducing report latency from 40 s to 6 s.",
    "team": "works closely with product and backend teams",
}

JOB = {
    "title": "AI Engineer, Agent Workflows",
    "seniority": "Mid level",
    "scope": "Design, ship and run LLM agents for logistics operations.",
    "requirements": [
        {"id": "r1", "text": "3+ years of professional software engineering with Python", "kind": "must", "keywords": ["Python"]},
        {"id": "r2", "text": "Built and shipped LLM applications to production", "kind": "must", "keywords": ["LLM", "agent"]},
        {"id": "r3", "text": "Evaluation of LLM output quality", "kind": "must", "keywords": ["evaluation"]},
        {"id": "r4", "text": "Backend fundamentals: APIs, queues, databases, observability", "kind": "must", "keywords": ["API", "Redis", "Postgres"]},
        {"id": "r5", "text": "Workflow orchestration (Temporal, Airflow, LangGraph)", "kind": "nice", "keywords": ["LangGraph", "Airflow", "Temporal"]},
        {"id": "r6", "text": "Logistics, supply chain or operations background", "kind": "nice", "keywords": ["Logistics", "shipment"]},
        {"id": "r7", "text": "Experience reducing LLM cost or latency", "kind": "nice", "keywords": ["cost", "latency"]},
    ],
}

PROFILE = {
    "skills": [
        {"text": "Python, FastAPI, Postgres, Redis", "quote": "Python, FastAPI, Postgres, Redis, LangGraph, OpenTelemetry, Docker", "confidence": 1.0}
    ],
    "experience": [
        {"title": "Machine Learning Engineer", "org": "RouteWise Logistics", "start": "Jan 2023", "end": "Present", "bullets": [Q["agent"], Q["eval"], Q["cost"]]},
        {"title": "Software Engineer", "org": "Finlytics", "start": "Jul 2021", "end": "Dec 2022", "bullets": [Q["apis"], Q["celery"]]},
    ],
    "projects": [],
    "education": [],
    "achievements": [{"text": "Resolved 38% of exception tickets without human help", "quote": Q["agent"], "confidence": 0.9}],
    "parse_confidence": 0.92,
}


def rating(dimension: str, value: int, why: str, quotes: list[str]) -> dict:
    return {"dimension": dimension, "rating": value, "reasoning": why, "quotes": quotes}


JUDGMENT = {
    "req_matches": [
        {"req_id": "r1", "level": "demonstrated", "quotes": [Q["backend"], Q["apis"]], "reasoning": "The resume shows about four years of professional Python work across two roles, including ownership of a production FastAPI service."},
        {"req_id": "r2", "level": "demonstrated", "quotes": [Q["agent"]], "reasoning": "The candidate designed and shipped a multi-step LLM agent with tool calling, and reports the share of tickets it resolves."},
        {"req_id": "r3", "level": "demonstrated", "quotes": [Q["eval"]], "reasoning": "An evaluation harness with 400 labeled tickets and regression checks in CI. It caught prompt regressions before release."},
        {"req_id": "r4", "level": "demonstrated", "quotes": [Q["backend"], Q["celery"]], "reasoning": "APIs, a Postgres schema, a Redis queue, background jobs with Celery and OpenTelemetry tracing are all documented."},
        {"req_id": "r5", "level": "demonstrated", "quotes": [Q["agent"]], "reasoning": "LangGraph is named as the orchestration layer of the shipped agent."},
        {"req_id": "r6", "level": "partial", "quotes": [Q["agent"]], "reasoning": "The current employer is a logistics company and the agent handles shipment exceptions. The resume does not describe wider supply chain work."},
        {"req_id": "r7", "level": "demonstrated", "quotes": [Q["cost"]], "reasoning": "A measured 45% cost reduction through model routing and caching."},
    ],
    "ratings": [
        rating("experience", 4, "Four years with ownership of production backend and LLM systems in the current role.", [Q["backend"]]),
        rating("domain", 3, "The problems solved match the role. The resume covers shipment exceptions but little else in logistics.", [Q["agent"]]),
        rating("impact", 4, "Several measured outcomes: ticket resolution rate, cost per ticket, report latency, regressions caught.", [Q["cost"], Q["celery"]]),
        rating("stability", 3, "Two roles in four years with no unexplained gaps. Tenures are about two years each.", [Q["agent"]]),
    ],
    "concerns": ["The resume does not state a location or a notice period."],
    "questions": [
        {"target": "r3", "question": "How did you choose the 400 labeled tickets, and which metrics did the regression checks track?", "strong_answer_shows": "a sampling method, one metric per failure type, and how CI blocks a release"},
        {"target": "r2", "question": "What broke first when the exception agent moved to production, and what did you change?", "strong_answer_shows": "specific failures and fixes, not general claims"},
        {"target": "r7", "question": "How did you measure that the smaller model did not lower quality when you cut cost by 45%?", "strong_answer_shows": "a shadow or A/B evaluation and a quality threshold"},
        {"target": "r6", "question": "Which parts of the logistics workflow, beyond shipment exceptions, have you worked on?", "strong_answer_shows": "concrete operations knowledge, such as carriers, SLAs or routing"},
        {"target": "stability", "question": "What drew you to move from Finlytics to RouteWise after two years?", "strong_answer_shows": "a clear, job-related reason and what you wanted to learn"},
    ],
}

DELAY_S = {JobSpec: 5.0, Profile: 6.5, MatchJudgment: 14.0}


class CannedModel:
    def __call__(self, schema, system, user, model):
        time.sleep(DELAY_S[schema])
        return schema.model_validate({JobSpec: JOB, Profile: PROFILE, MatchJudgment: JUDGMENT}[schema])


app.dependency_overrides[llm_config] = lambda: (CannedModel(), {"fast": "demo replay", "strong": "demo replay"})

if __name__ == "__main__":
    uvicorn.run(app, port=PORT, log_level="warning")
