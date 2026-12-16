import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from typing import Callable, TypeVar

from pydantic import ValidationError

from .adapters import prompts
from .adapters.llm import Extract, LLMError
from .adapters.redact import redact
from .domain.decide import decide
from .domain.evidence import check
from .domain.schemas import (
    Decision,
    EvidenceCheck,
    JobSpec,
    MatchJudgment,
    Profile,
    Report,
    ScoreCard,
    Step,
    StepName,
)
from .domain.score import score

T = TypeVar("T")
OnStep = Callable[[Step], None]


def run_step(on_step: OnStep, name: StepName, work: Callable[[], T], describe: Callable[[T], str]) -> T:
    """Reports a step as running, then done with details and timing, or failed with the reason. Errors propagate."""
    on_step(Step(name=name, state="running"))
    started = time.perf_counter()
    try:
        result = work()
    except Exception as e:
        on_step(Step(name=name, state="failed", detail=str(e), seconds=round(time.perf_counter() - started, 1)))
        raise
    on_step(Step(name=name, state="done", detail=describe(result), seconds=round(time.perf_counter() - started, 1)))
    return result


def _job_from(jd: str, extract: Extract, model: str) -> JobSpec:
    """Accepts a ready JobSpec as JSON (the Assignment 1 output) or raw JD text."""
    try:
        job = JobSpec.model_validate_json(jd)
    except (ValidationError, ValueError):
        job = extract(JobSpec, prompts.JD_SYSTEM, prompts.jd_user(jd), model)
    if not job.requirements:
        raise LLMError("No requirements could be read from the job description. Add more detail and try again.")
    return job


def _describe_job(job: JobSpec) -> str:
    kinds = Counter(r.kind for r in job.requirements)
    return f"{len(job.requirements)} requirements ({kinds['must']} must, {kinds['nice']} nice)"


def _describe_profile(p: Profile) -> str:
    return f"{len(p.experience)} roles, {len(p.skills)} skills, {len(p.projects)} projects"


def _describe_check(result: tuple[MatchJudgment, EvidenceCheck]) -> str:
    evidence = result[1]
    quotes = "Every quote found in the resume" if evidence.unverified_ratio == 0 else f"{evidence.unverified_ratio:.0%} of quotes not found"
    return f"{quotes}. Keyword check disagrees on {len(evidence.disagreements)}"


def _score_and_decide(
    job: JobSpec, profile: Profile, judgment: MatchJudgment, evidence: EvidenceCheck
) -> tuple[ScoreCard, Decision]:
    card = score(job, judgment)
    return card, decide(job, profile, judgment, card, evidence)


def run(
    jd: str,
    resume: str,
    extract: Extract,
    models: dict[str, str],
    name: str | None = None,
    on_step: OnStep = lambda step: None,
) -> Report:
    redacted = run_step(on_step, "redact", lambda: redact(resume, name), lambda r: r.summary())
    clean = redacted.text

    with ThreadPoolExecutor(max_workers=2) as pool:
        job_f = pool.submit(
            run_step, on_step, "parse_jd", lambda: _job_from(jd, extract, models["fast"]), _describe_job
        )
        profile_f = pool.submit(
            run_step,
            on_step,
            "parse_resume",
            lambda: extract(Profile, prompts.RESUME_SYSTEM, prompts.resume_user(clean), models["fast"]),
            _describe_profile,
        )
        job, profile = job_f.result(), profile_f.result()

    raw = run_step(
        on_step,
        "judge",
        lambda: extract(
            MatchJudgment,
            prompts.MATCH_SYSTEM,
            prompts.match_user(job.model_dump_json(), profile.model_dump_json(), clean),
            models["strong"],
        ),
        lambda j: f"{len(j.req_matches)} requirements judged, {len(j.questions)} interview questions",
    )

    judgment, evidence = run_step(on_step, "verify", lambda: check(job, raw, clean), _describe_check)

    card, decision = run_step(
        on_step,
        "score",
        lambda: _score_and_decide(job, profile, judgment, evidence),
        lambda r: f"{r[0].total} out of 100, {r[1].label.replace('_', ' ')}",
    )
    return Report(
        job=job,
        profile=profile,
        judgment=judgment,
        scorecard=card,
        evidence=evidence,
        decision=decision,
        redacted_resume=clean,
        models=models,
    )
