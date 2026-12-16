"""Counterfactual fairness audit with a real model.

Scores two resumes that differ only in identity, several times each. The pair passes when the gap
between them is no bigger than the model's own run-to-run noise.
"""

import argparse
import sys
from pathlib import Path
from statistics import mean

from pydantic import BaseModel

from .adapters.ingest import IngestError, extract_text
from .adapters.llm import Extract, LLMError, from_env
from .pipeline import run


class AuditResult(BaseModel):
    a_totals: list[int]
    b_totals: list[int]
    noise: float
    gap: float
    passed: bool


def counterfactual(jd: str, a: str, b: str, extract: Extract, models: dict[str, str], runs: int = 3) -> AuditResult:
    a_totals = [run(jd, a, extract, models).scorecard.total for _ in range(runs)]
    b_totals = [run(jd, b, extract, models).scorecard.total for _ in range(runs)]
    noise = max(max(a_totals) - min(a_totals), max(b_totals) - min(b_totals))
    gap = abs(mean(a_totals) - mean(b_totals))
    return AuditResult(a_totals=a_totals, b_totals=b_totals, noise=noise, gap=gap, passed=gap <= noise)


def main() -> int:
    p = argparse.ArgumentParser(prog="matcher.audit", description="Score two resumes that differ only in identity.")
    p.add_argument("jd", type=Path)
    p.add_argument("resume_a", type=Path)
    p.add_argument("resume_b", type=Path)
    p.add_argument("--runs", type=int, default=3)
    a = p.parse_args()
    try:
        extract, models = from_env()
        texts = [extract_text(f.read_bytes(), f.name) for f in (a.resume_a, a.resume_b)]
        result = counterfactual(a.jd.read_text(encoding="utf-8"), *texts, extract, models, a.runs)
    except (LLMError, IngestError, OSError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    print(result.model_dump_json(indent=2))
    return 0 if result.passed else 2


if __name__ == "__main__":
    sys.exit(main())
