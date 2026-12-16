import argparse
import sys
from pathlib import Path

from .adapters.ingest import IngestError, extract_text
from .adapters.llm import LLMError, from_env
from .domain.report import to_markdown
from .domain.schemas import Step
from .pipeline import run


def print_step(step: Step) -> None:
    if step.state != "running":
        print(f"... {step.name}: {step.detail} ({step.seconds}s)", file=sys.stderr)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="matcher", description="Score a resume against a job description.")
    p.add_argument("jd", type=Path, help="job description (.txt) or a JobSpec .json")
    p.add_argument("resume", type=Path, help="resume (.pdf, .docx or .txt)")
    p.add_argument("--name", help="candidate name to scrub from the text")
    p.add_argument("--json", action="store_true", help="print JSON instead of Markdown")
    a = p.parse_args()
    try:
        extract, models = from_env()
        jd = a.jd.read_text(encoding="utf-8")
        resume = extract_text(a.resume.read_bytes(), a.resume.name)
        report = run(jd, resume, extract, models, a.name, on_step=print_step)
    except (LLMError, IngestError, OSError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    print(report.model_dump_json(indent=2) if a.json else to_markdown(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
