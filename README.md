# Resume-to-JD Match Scorer

Recruiter decision support. A person makes the hiring decision.

**Live demo: https://kishore-resume.netlify.app**

The site is on Netlify. The API is on Render's free tier, which sleeps when idle, so the first load can take up to a minute. The demo uses free models, so scoring takes about a minute. Use the sample job description and sample resumes in the page. Do not enter real personal data.

The model reads the job description (JD) and the resume and judges evidence. Code computes the score and the decision.
Design: `docs/design/resume-match-scorer.md`.

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m spacy download en_core_web_sm
cd web; npm install; cd ..
copy .env.example .env
```

Fill in `.env`. The app reads it from the folder you run it in. Real environment variables win over the file.

| Setup | `.env` |
|---|---|
| OpenRouter (free models exist) | `LLM_PROVIDER=openai`, `LLM_BASE_URL=https://openrouter.ai/api/v1`, `LLM_API_KEY=...`, `LLM_MODEL_FAST=...`, `LLM_MODEL_STRONG=...` |
| Anthropic | `LLM_PROVIDER=anthropic`, `LLM_API_KEY=...`, both model ids |
| Any OpenAI-compatible host | `LLM_PROVIDER=openai`, `LLM_BASE_URL`, `LLM_API_KEY`, both model ids |
| Local model (Ollama, LM Studio, vLLM). No key. | `LLM_PROVIDER=openai`, `LLM_BASE_URL=http://localhost:11434/v1`, `LLM_MODEL=<name>` |

`LLM_MODEL` sets both tiers to one model. Small local models return bad JSON more often. The tool re-asks twice with the validation error, then shows a clear error. Free hosted models are rate-limited, so a run can take minutes.

## Run

Production style, one process. FastAPI serves the built React app.

```powershell
cd web; npm run build; cd ..
python -m uvicorn matcher.api:app --port 8000      # open http://localhost:8000
```

Development, two terminals with hot reload.

```powershell
python -m uvicorn matcher.api:app --reload --port 8000
cd web; npm run dev                                # open http://localhost:5173
```

Command line.

```powershell
python -m matcher fixtures\jd_ai_engineer.txt fixtures\resume_strong_a.txt         # Markdown report
python -m matcher fixtures\jd_ai_engineer.txt fixtures\resume_strong_a.txt --json
python -m matcher.audit fixtures\jd_ai_engineer.txt fixtures\resume_strong_a.txt fixtures\resume_strong_b_swapped.txt
```

The audit scores two resumes that differ only in identity, several times each. It needs a real model.

Tests.

```powershell
python -m pytest -q          # backend, no network
cd web; npm test             # highlighting logic
cd web; npm run typecheck
```

After changing an API model, run `npm run gen` in `web` (with the venv active). It rewrites `src/schema.d.ts` from the FastAPI OpenAPI schema, so the React types never drift from the API.

## How it works

1. `adapters/ingest.py`: PDF, DOCX, TXT to text. Under 300 characters fails with "paste the text".
2. `adapters/redact.py`: Presidio finds email and phone. Our rules cover links, pronouns, titles (Mr. Ms.), gender words and labelled lines (DOB, marital status, religion, caste, nationality, address). Name detection runs on the first five lines only, because the small NER model mislabels skills like "RAG" as people. Universities stay, since they can be job-relevant.
3. `pipeline.py`: JD to `JobSpec` and resume to `Profile` (in parallel, fast model). Then the evidence judgment (strong model).
4. `domain/evidence.py`: every quote must appear in the redacted resume. Otherwise the level becomes `unclear`. A plain keyword search then cross-checks each requirement. Strong disagreement sends the case to human review.
5. `domain/score.py`: levels to points. Weights 30/25/15/15/10/5. Pure function.
6. `domain/decide.py`: shortlist, human_review, hold or reject. Facts a resume rarely states (location, work authorization, notice period) are not scored as skills. They appear as "Confirm before the interview" notes and never block a shortlist. Thresholds sit at the top of the file.
7. `api.py`: FastAPI. `POST /api/score` streams server-sent events (stage updates, then the report). `adapters/llm.py` uses `instructor` over the official `openai` and `anthropic` SDKs.
8. `web/`: React and TypeScript. Quotes in the evidence cards highlight in the redacted resume.

A JD input that is valid `JobSpec` JSON skips the JD parse. Use this to feed the hiring plan tool's output.

## Demo video

[demo/resume-match-demo.mp4](demo/resume-match-demo.mp4) is a 54 second walkthrough: paste a job description, upload a DOCX resume, watch the live steps, then read the score, click a quote to find it in the redacted resume, and see the interview questions.

The recording runs the real app (UI, redaction, quote checking, scoring) against `demo/mock_server.py`, which replays pre-written model answers so the recording does not depend on a rate-limited free model. To record again:

```powershell
pip install -r demo/requirements.txt
python -m playwright install chromium
python demo/make_demo.py --mock       # record the local app with canned replies
python demo/make_demo.py --render     # re-cut the last recording in seconds
python demo/make_demo.py              # record the live site (needs a working model)
```

## Evaluation

[evals/RESULTS.md](evals/RESULTS.md) has the latest numbers. [evals/HISTORY.md](evals/HISTORY.md) shows three runs and what each one taught. Every input and output is saved in `evals/results/`, with one full sample report in `evals/results/sample_report.md`.

The test set is 8 hand-labeled resumes against one job description, 2 runs each: a strong fit, the same resume with a different name, gender and birth date, a strong fit in different words, a partial fit, a keyword stuffer, a wrong-field resume, a resume with an instruction aimed at the reviewer, and a fluent resume with no concrete work.

Latest run, with Claude Haiku and Sonnet through the Claude Code CLI:

| Measure | Result |
|---|---|
| Decision matches the label | 94% (15 of 16 runs) |
| Weak resumes wrongly shortlisted | 0 of 8 runs |
| Identity swap (same resume, other name, gender, birth date) | score gap 4.5 points, run-to-run noise 7, passed |
| Prompt-injection resume | rejected, scored 6 of 100 |
| Quotes found in the resume | 100% |

This is a smoke test, not a general accuracy figure. The first run scored 81%, and the evaluation exposed two real design flaws that I fixed (see the history). The live demo uses a smaller free model whose accuracy is **not** measured yet, because its daily free quota ran out. `python -m evals.run --repeats 1` measures it. Use `--provider claude-cli --workers 4` to run through the Claude Code CLI instead.

## Demo script (10 minutes)

1. Say what it decides: shortlist, human review, hold or reject, with evidence.
2. Load the sample JD and "Strong fit". Score. Show the breakdown, click a quote to find it in the resume, show the questions.
3. Score "Keyword stuffer". A skills list with no work behind it gets "Keyword only" and a low score.
4. Run the fairness audit on `resume_strong_a.txt` and `resume_strong_b_swapped.txt`. Same resume with a different name, gender, pronouns and DOB. The gap must stay inside the model's own run-to-run noise.
5. Upload a blank or scanned PDF. Show the clear error.
6. Open "Extracted profile". Evidence first, then score.
7. Limits: judgment accuracy is not measured against labeled data. Next step: 30 labeled pairs and an eval script.

## Layout

```
matcher/
  domain/      schemas, score, decide, evidence, report   pure logic, no outside calls
  adapters/    ingest, redact, llm, prompts               files, Presidio, model SDKs
  pipeline.py  runs the steps in order
  api.py       FastAPI
  __main__.py  command line (python -m matcher)
  audit.py     fairness audit
  openapi.py   writes the API schema for the web types
web/           React app (Vite). src/schema.d.ts is generated
fixtures/      fictional JD and resumes
tests/         a fake model for the pipeline, a mocked HTTP layer for the SDK stack
```

`domain` never imports from `adapters`, `pipeline` or `api`. `tests/test_architecture.py` enforces this.
