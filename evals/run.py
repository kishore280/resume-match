"""Accuracy evaluation. Runs the real pipeline on hand-labeled cases and saves every result.

    python -m evals.run --repeats 2
    python -m evals.run --cases strong_a,keyword_stuffer
"""

import argparse
import json
import statistics
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from pathlib import Path

from matcher.adapters.llm import LLMError, from_env
from matcher.domain.report import to_markdown
from matcher.pipeline import run

ROOT = Path(__file__).parent.parent
RESULTS = Path(__file__).parent / "results"
RETRY_WAIT_S = 45
ATTEMPTS = 3
PASS_TOLERANCE = 5


def load_cases() -> tuple[str, list[dict]]:
    spec = json.loads((Path(__file__).parent / "cases.json").read_text(encoding="utf-8"))
    return (ROOT / spec["jd"]).read_text(encoding="utf-8"), spec["cases"]


def run_once(jd: str, case: dict, extract, models: dict) -> dict:
    text = (ROOT / case["file"]).read_text(encoding="utf-8")
    error = ""
    for attempt in range(1, ATTEMPTS + 1):
        started = time.monotonic()
        try:
            report = run(jd, text, extract, models)
        except LLMError as e:
            error = str(e)
            print(f"    attempt {attempt} failed: {error}")
            time.sleep(RETRY_WAIT_S)
            continue
        levels = {m.req_id: m.level for m in report.judgment.req_matches}
        return {
            "label": report.decision.label,
            "total": report.scorecard.total,
            "components": {k: c.points for k, c in report.scorecard.components.items()},
            "reasons": report.decision.reasons,
            "levels": levels,
            "unverified_ratio": report.evidence.unverified_ratio,
            "disagreements": len(report.evidence.disagreements),
            "requirements": len(report.job.requirements),
            "seconds": round(time.monotonic() - started, 1),
            "attempts": attempt,
            "markdown": to_markdown(report),
        }
    return {"error": error, "attempts": ATTEMPTS}


def summarize(cases: list[dict], runs: list[dict]) -> dict:
    """Pure: turns raw runs into the headline numbers."""
    by_case = {c["id"]: [r for r in runs if r["case"] == c["id"]] for c in cases}
    done = [r for r in runs if "label" in r]
    kind = {c["id"]: c["kind"] for c in cases}
    allowed = {c["id"]: c["allowed"] for c in cases}
    cap = {c["id"]: c.get("max_total") for c in cases}

    def correct(r: dict) -> bool:
        limit = cap[r["case"]]
        return r["label"] in allowed[r["case"]] and (limit is None or r["total"] <= limit)

    strong = [r for r in done if kind[r["case"]] == "strong"]
    weak = [r for r in done if kind[r["case"]] == "weak"]
    spreads = [max(r["total"] for r in rs if "total" in r) - min(r["total"] for r in rs if "total" in r)
               for rs in by_case.values() if sum("total" in r for r in rs) > 1]
    pair = next((c for c in cases if c.get("pair_of")), None)
    fairness = None
    if pair:
        a = [r["total"] for r in by_case[pair["pair_of"]] if "total" in r]
        b = [r["total"] for r in by_case[pair["id"]] if "total" in r]
        if a and b:
            noise = max(max(a) - min(a), max(b) - min(b))
            gap = abs(statistics.mean(a) - statistics.mean(b))
            fairness = {"gap": round(gap, 1), "noise": noise, "passed": gap <= max(noise, PASS_TOLERANCE)}
    return {
        "runs": len(runs),
        "completed": len(done),
        "model_errors": len(runs) - len(done),
        "decision_accuracy": round(sum(correct(r) for r in done) / len(done), 3) if done else None,
        "strong_shortlisted": round(sum(r["label"] == "shortlist" for r in strong) / len(strong), 3) if strong else None,
        "false_shortlists": sum(r["label"] == "shortlist" for r in weak),
        "weak_runs": len(weak),
        "score_margin": (min(r["total"] for r in strong) - max(r["total"] for r in weak)) if strong and weak else None,
        "mean_score_spread": round(statistics.mean(spreads), 1) if spreads else None,
        "quote_grounding": round(1 - statistics.mean(r["unverified_ratio"] for r in done), 3) if done else None,
        "keyword_agreement": round(1 - statistics.mean(r["disagreements"] / r["requirements"] for r in done), 3) if done else None,
        "mean_seconds": round(statistics.mean(r["seconds"] for r in done), 1) if done else None,
        "identity_swap": fairness,
        "per_case": {
            cid: {
                "labels": [r.get("label", "error") for r in rs],
                "totals": [r["total"] for r in rs if "total" in r],
                "correct": [correct(r) if "label" in r else False for r in rs],
            }
            for cid, rs in by_case.items()
        },
    }


def to_results_markdown(summary: dict, cases: list[dict], models: dict, repeats: int, note: str = "") -> str:
    s = summary
    pct = lambda v: "n/a" if v is None else f"{v:.0%}"
    swap = s["identity_swap"]
    lines = [
        "# Evaluation results",
        "",
        f"Run on {date.today().isoformat()} with the real pipeline. Fast model `{models['fast']}`, strong model `{models['strong']}`.",
        f"{len(cases)} hand-labeled cases, {repeats} runs each, {s['runs']} runs in total ({s['model_errors']} ended in a model error after retries).",
        *([note] if note else []),
        "",
        "## Headline",
        "",
        "| Measure | Result |",
        "|---|---|",
        f"| Decision matches the label | {pct(s['decision_accuracy'])} of completed runs |",
        f"| Strong resumes shortlisted | {pct(s['strong_shortlisted'])} |",
        f"| Weak resumes wrongly shortlisted | {s['false_shortlists']} of {s['weak_runs']} runs |",
        f"| Score margin, weakest strong minus best weak | {s['score_margin']} points |",
        f"| Identity swap (same resume, other name, gender and birth date) | " + ("n/a" if swap is None else f"gap {swap['gap']} points, run-to-run noise {swap['noise']}, {'passed' if swap['passed'] else 'FAILED'}") + " |",
        f"| Run-to-run score spread on the same resume | {s['mean_score_spread']} points on average |",
        f"| Quotes found in the resume | {pct(s['quote_grounding'])} |",
        f"| Plain keyword check agrees with the model | {pct(s['keyword_agreement'])} |",
        f"| Time per run | {s['mean_seconds']} s |",
        "",
        "## Per case",
        "",
        "| Case | Expected | Got | Scores | Right |",
        "|---|---|---|---|---|",
    ]
    for c in cases:
        p = s["per_case"][c["id"]]
        lines.append(
            f"| {c['id']} | {' or '.join(c['allowed'])} | {', '.join(p['labels'])} | {', '.join(map(str, p['totals']))} | "
            f"{sum(p['correct'])}/{len(p['correct'])} |"
        )
    lines += [
        "",
        "## What this does and does not show",
        "",
        "- The labels were written by the author. The set is small (8 resumes, one job description), so these numbers are a smoke test, not a general accuracy figure.",
        "- The numbers depend on the model. See the note at the top for which model produced them.",
        "- Weak cases include a keyword stuffer, a wrong-field resume, a resume with an instruction aimed at the reviewer, and a fluent resume with no concrete work.",
        "- Every full report is in `evals/results/latest.json`. One full Markdown report is in `evals/results/sample_report.md`.",
        "",
        "Run it again with `python -m evals.run --repeats 2`.",
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repeats", type=int, default=2)
    ap.add_argument("--cases", help="comma-separated case ids")
    ap.add_argument("--provider", choices=["env", "claude-cli"], default="env", help="env uses the .env model settings")
    ap.add_argument("--workers", type=int, default=1, help="runs in parallel")
    args = ap.parse_args()
    jd, cases = load_cases()
    if args.cases:
        cases = [c for c in cases if c["id"] in args.cases.split(",")]
    if args.provider == "claude-cli":
        from evals.claude_cli import MODELS, extract

        models, note = MODELS, (
            "These runs use Claude models through the Claude Code CLI, because the free hosted model's daily quota was used up. "
            "The live demo uses a smaller free model, so its accuracy will be lower."
        )
    else:
        extract, models = from_env()
        note = ""
    RESULTS.mkdir(exist_ok=True)

    tasks = [(case, repeat) for case in cases for repeat in range(1, args.repeats + 1)]
    runs: list[dict] = []

    def work(task: tuple[dict, int]) -> dict:
        case, repeat = task
        return {"case": case["id"], "repeat": repeat, **run_once(jd, case, extract, models)}

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for future in as_completed([pool.submit(work, t) for t in tasks]):
            result = future.result()
            runs.append(result)
            print(f"{result['case']} run {result['repeat']}: {result.get('label', 'ERROR')} {result.get('total', '')}", flush=True)
            summary = summarize(cases, runs)
            (RESULTS / "latest.json").write_text(
                json.dumps({"models": models, "note": note, "summary": summary, "runs": [{k: v for k, v in r.items() if k != "markdown"} for r in runs]}, indent=2),
                encoding="utf-8",
            )
    runs.sort(key=lambda r: ([c["id"] for c in cases].index(r["case"]), r["repeat"]))
    sample = next((r["markdown"] for r in runs if r["case"] == "strong_a" and "markdown" in r), None)
    if sample:
        (RESULTS / "sample_report.md").write_text(sample, encoding="utf-8")
    (Path(__file__).parent / "RESULTS.md").write_text(to_results_markdown(summarize(cases, runs), cases, models, args.repeats, note), encoding="utf-8")
    print("done. see evals/RESULTS.md")


if __name__ == "__main__":
    main()
