import os
import queue
import threading
from collections.abc import Iterable
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.sse import EventSourceResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .adapters.ingest import IngestError, extract_text
from .adapters.llm import Extract, LLMError, from_env
from .domain.report import to_markdown
from .domain.schemas import Report, Step
from .pipeline import run, run_step

ROOT = Path(__file__).parent.parent
FIXTURES = ROOT / "fixtures"
WEB_DIST = ROOT / "web" / "dist"

SAMPLES = [
    ("jd_ai_engineer.txt", "jd", "AI Engineer, agent workflows"),
    ("resume_strong_a.txt", "resume", "Strong fit"),
    ("resume_strong_b_swapped.txt", "resume", "Strong fit, identity swapped"),
    ("resume_stuffer.txt", "resume", "Keyword stuffer"),
    ("resume_wrong_domain.txt", "resume", "Wrong domain"),
]


class Health(BaseModel):
    fast: str
    strong: str


class Sample(BaseModel):
    id: str
    kind: Literal["jd", "resume"]
    label: str
    text: str


class StepEvent(BaseModel):
    type: Literal["step"] = "step"
    step: Step


class ReportEvent(BaseModel):
    type: Literal["report"] = "report"
    report: Report
    markdown: str


class ErrorEvent(BaseModel):
    type: Literal["error"] = "error"
    message: str


ScoreEvent = Annotated[StepEvent | ReportEvent | ErrorEvent, Field(discriminator="type")]


def llm_config() -> tuple[Extract, dict[str, str]]:
    try:
        return from_env()
    except LLMError as e:
        raise HTTPException(status_code=503, detail=str(e)) from e


Llm = Annotated[tuple[Extract, dict[str, str]], Depends(llm_config)]

app = FastAPI(title="Resume match")

ALLOWED_ORIGINS = [o.strip() for o in os.environ.get("ALLOWED_ORIGINS", "").split(",") if o.strip()]
if ALLOWED_ORIGINS:
    app.add_middleware(CORSMiddleware, allow_origins=ALLOWED_ORIGINS, allow_methods=["GET", "POST"], allow_headers=["*"])


@app.get("/api/health")
def health(llm: Llm) -> Health:
    return Health(**llm[1])


@app.get("/api/samples")
def samples() -> list[Sample]:
    return [
        Sample(id=file, kind=kind, label=label, text=(FIXTURES / file).read_text(encoding="utf-8"))
        for file, kind, label in SAMPLES
    ]


def _scoring_events(
    jd: str, resume: bytes, filename: str, name: str | None, extract: Extract, models: dict[str, str]
) -> Iterable[StepEvent | ReportEvent | ErrorEvent]:
    """Runs the blocking pipeline in a thread and yields its stage updates as they happen."""
    out: queue.Queue[StepEvent | ReportEvent | ErrorEvent | None] = queue.Queue()

    def work() -> None:
        def on_step(step: Step) -> None:
            out.put(StepEvent(step=step))

        try:
            text = run_step(on_step, "read", lambda: extract_text(resume, filename), lambda t: f"{len(t):,} characters")
            report = run(jd, text, extract, models, name, on_step)
            out.put(ReportEvent(report=report, markdown=to_markdown(report)))
        except (LLMError, IngestError) as e:
            out.put(ErrorEvent(message=str(e)))
        finally:
            out.put(None)

    threading.Thread(target=work, daemon=True).start()
    while (event := out.get()) is not None:
        yield event


@app.post("/api/score", response_class=EventSourceResponse)
def score(
    llm: Llm,
    jd: Annotated[str, Form()],
    resume_text: Annotated[str, Form()] = "",
    name: Annotated[str, Form()] = "",
    resume_file: Annotated[UploadFile | None, File()] = None,
) -> Iterable[ScoreEvent]:
    extract, models = llm
    if not jd.strip():
        yield ErrorEvent(message="Add a job description first.")
        return
    if resume_file is not None and resume_file.filename:
        resume, filename = resume_file.file.read(), resume_file.filename
    else:
        resume, filename = resume_text.encode(), "pasted.txt"
    yield from _scoring_events(jd, resume, filename, name or None, extract, models)


if WEB_DIST.exists():
    app.mount("/", StaticFiles(directory=WEB_DIST, html=True), name="web")
