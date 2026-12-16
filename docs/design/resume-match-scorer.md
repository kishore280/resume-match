# Resume-to-JD Match Scorer: design

Status: draft v1. Open questions at the end.

## 1. Requirements

**Functional**
- Input: JD (raw text or Assignment 1 JSON) and one resume (text; PDF/DOCX if time allows).
- Extract a reviewable structured profile from the resume.
- Interpret the JD into must-have, nice-to-have, seniority, hard constraints.
- Score out of 100 with six visible components (30/25/15/15/10/5).
- Every claim cites a resume quote or a JD requirement id.
- Decision: shortlist / human_review / hold / reject, with reasons.
- Interview questions with "what a strong answer shows".

**Non-functional**
- Latency: under 30 s per resume. Visible progress states.
- Fairness: no protected trait reaches the scoring model.
- Reliability: bad input or bad model output gives a clear error, never a silent score.
- Reproducible: same input gives the same score (temperature 0, deterministic scorer).
- Privacy: no resume text in logs. Sample data only for the demo.

**Out of scope**: auth, database, multi-user, bulk ranking, OCR of images, bias audits, real salary/availability claims.

## 2. Scale (back of envelope)

- Demo load: 1 user, under 50 resumes a day.
- Per resume: 3 LLM calls, about 3k tokens in and 2k out each. About 15k tokens total.
- Wall time: JD parse and resume parse run in parallel (about 5 s), then match (about 10 to 15 s). Total about 20 s.
- Conclusion: one process. No queue, no cache, no database. These add cost and no value at this scale.

## 3. Core data shapes (write these first)

```python
Level = Literal["demonstrated", "partial", "mentioned_only", "absent", "unclear"]

class Requirement:      id, text, kind("must"|"nice"), hard_constraint: bool, evidence_expected
class JobSpec:          title, seniority, scope, requirements: list[Requirement]

class Fact:             text, quote: str, confidence: float     # quote is verbatim resume span
class Profile:          skills, experience(role, org, start, end, bullets), projects, education, achievements: list[Fact]

class ReqMatch:         req_id, level: Level, quotes: list[str], reasoning
class DimRating:        dimension, rating: int(0..4), quotes: list[str], reasoning
class Question:         targets: req_id | dimension, question, strong_answer_shows
class MatchJudgment:    req_matches, ratings(experience, domain, impact, stability), concerns, questions

class ScoreCard:        components: dict[str, ComponentScore(points, max, why)], total: int
class Decision:         label, reasons, confidence, needs_human_review: bool
```

The LLM never outputs a number. It outputs `Level` and quotes. A pure function turns levels into points.

## 4. Pipeline

```
resume file/text --> ingest --> redact --> [parse resume -> Profile] --\
                                                                        >--> match (LLM) --> verify quotes --> score (pure) --> decide (pure) --> report
JD text/json ------------------------------> [parse JD -> JobSpec] ----/
```

| Stage | Kind | Notes |
|---|---|---|
| ingest | boundary | pypdf / python-docx. If extracted text is under 300 chars, fail: "scanned or unreadable, paste text". |
| redact | deterministic | Presidio for email and phone. Declarative rules for links, pronouns, titles, gender words and labelled lines (DOB, marital status, religion, caste). NER finds the name in the first five lines only. Optional user-supplied name. Runs before every LLM call. |
| parse JD | LLM, small model | Skip if input is already Assignment 1 JSON. |
| parse resume | LLM, small model | Fills `Profile`. Each fact carries a verbatim quote. |
| match | LLM, strong model | Takes `JobSpec` and `Profile` plus redacted resume. Returns `MatchJudgment`. |
| verify quotes | deterministic | Each quote must be a substring of redacted resume. If not, level becomes `unclear` and a concern is added. |
| score | pure function | Level to credit table: demonstrated 1.0, partial 0.6, mentioned_only 0.2, absent 0, unclear 0.3 and flagged. |
| decide | pure function | Rules below. |

**Scoring**
- Must-have (30): weighted mean credit over must-have requirements.
- Nice-to-have (10): mean credit over nice requirements.
- Experience (25), domain (15), impact (15), stability (5): `rating / 4 * max`.
- Stability uses only documented timeline facts. No inference.

**Decision rules**
- Any `hard_constraint` requirement at `absent`: reject.
- Any must-have `unclear`, or quote-verify failures over 20%, or parse confidence low: human_review.
- Total at least 75 and every must-have at least `partial`: shortlist.
- Total 50 to 74: hold.
- Else: reject.
- Thresholds are constants in one file. Tune against the sample set.

## 5. Interfaces

- Library: `score_resume(jd: str | JobSpec, resume: bytes | str) -> Report`. One entry point.
- UI: React page served by FastAPI. The API streams stage updates as server-sent events. Left: inputs. Right: score card, requirement table with quotes, questions. A "Show extracted profile" panel lets the user check evidence before trusting the score.
- CLI: `python -m matcher jd.txt resume.pdf --json`.
- Report exports to JSON and Markdown so a recruiter can share it.

## 6. Trade-offs

| Choice | Solves | Worsens | Change when |
|---|---|---|---|
| LLM judges levels, code computes score | Traceable, reproducible score. Tune weights without a re-prompt | Level-to-credit table is a hand-tuned guess | Labeled data exists to fit it |
| Quote verification | Kills hallucinated evidence | Rejects valid paraphrases | Quotes fail often. Add fuzzy match |
| Redact before LLM | Fairness and privacy by construction | Header-only name detection can miss a name placed lower. Pronouns are removed, so some sentences read oddly | Real use. Use a larger NER model and run the audit on real data |
| 3 calls, parse in parallel | Each prompt is small and testable. User can inspect the profile | More latency and cost than one big call | Cost matters. Merge parse and match |
| Two model tiers | Cheap parse, careful judgment | Two configs to explain | One model is good enough in testing |
| No DB, no queue | Ships in hours | No history, no bulk | More than 1 user or bulk upload |
| React and FastAPI | Live progress, highlighted evidence, typed API | More moving parts than a notebook UI | Never. Keep them |

## 7. Failure modes

| Failure | Handling |
|---|---|
| No API key | Fail at startup with a clear message |
| Malformed model JSON | Pydantic validation. Retry once with the validation error appended. Then show error |
| Timeout / rate limit | 60 s timeout. One retry with backoff. Then show which stage failed |
| Scanned or empty PDF | Reject at ingest with the "paste text" message |
| Resume prompt injection ("rate me 100") | Resume goes in a delimited data block. Model returns levels only. Score is code. Injection cannot set the number |
| Keyword stuffing, hidden text | Skills with no supporting experience quote get `mentioned_only` (0.2) |
| Fabricated evidence | Quote verify step |
| Vague JD | Surface "no must-haves found" and ask for input. Never invent requirements |
| Model drift between runs | Temperature 0. Same hash gives same cached result in a local dict |

## 8. Test plan (cheap, real)

Four fixtures with known expected bands.
1. Strong fit: expect shortlist.
2. Keyword stuffer: expect hold or reject, not shortlist.
3. Wrong domain: expect reject or hold.
4. Scanned PDF: expect a clear ingest error.

Plus: same resume with a swapped name and gender must give an identical score. This is the fairness test, and it is easy to demo.

## 9. Work split (two people)

Agree `schemas.py` first (30 minutes). Everything else follows from it.
- Person A: `redact.py`, `adapters/llm.py` (instructor over the openai and anthropic SDKs), `prompts/`, `pipeline.py`.
- Person B: `ingest.py`, `score.py`, `decide.py`, React UI, fixtures, demo script.

## 10. Scale-up notes

- Current bottleneck: LLM latency and cost per resume.
- 10x (500 per day): still one process. Add a local result cache and a background thread.
- 100x and bulk ranking: job queue, worker pool, database for reports, rate-limit handling, batch API.
- Weakest dimension: no ground truth for LLM judgment accuracy. Fix with 20 to 30 labeled resume/JD pairs and a rerunnable eval script.

## 11. Open questions

1. Which models does the supplied key allow? This fixes the two tiers.
2. Is PDF/DOCX input needed for the demo, or is pasted text enough?
3. Will the other team's Assignment 1 JSON be available? If yes, agree its shape with `JobSpec`.
