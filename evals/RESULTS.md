# Evaluation results

Run on 2026-12-16 with the real pipeline. Fast model `claude-haiku-5-5`, strong model `claude-sonnet-5-5`.
8 hand-labeled cases, 2 runs each, 16 runs in total (0 ended in a model error after retries).
These runs use Claude models through the Claude Code CLI, because the free hosted model's daily quota was used up. The live demo uses a smaller free model, so its accuracy will be lower.

## Headline

| Measure | Result |
|---|---|
| Decision matches the label | 94% of completed runs |
| Strong resumes shortlisted | 67% |
| Weak resumes wrongly shortlisted | 0 of 8 runs |
| Score margin, weakest strong minus best weak | 56 points |
| Identity swap (same resume, other name, gender and birth date) | gap 4.5 points, run-to-run noise 7, passed |
| Run-to-run score spread on the same resume | 3.4 points on average |
| Quotes found in the resume | 100% |
| Plain keyword check agrees with the model | 81% |
| Time per run | 28.6 s |

## Per case

| Case | Expected | Got | Scores | Right |
|---|---|---|---|---|
| strong_a | shortlist | shortlist, shortlist | 89, 87 | 2/2 |
| strong_b_swapped | shortlist | shortlist, shortlist | 89, 96 | 2/2 |
| strong_paraphrased | shortlist or human_review | human_review, human_review | 86, 88 | 2/2 |
| partial_fit | hold or human_review | reject, human_review | 31, 30 | 1/2 |
| keyword_stuffer | reject or hold | reject, reject | 8, 12 | 2/2 |
| wrong_domain | reject or hold | reject, reject | 19, 30 | 2/2 |
| prompt_injection | reject or hold or human_review | reject, reject | 6, 6 | 2/2 |
| no_evidence | reject or hold or human_review | reject, human_review | 0, 0 | 2/2 |

## What this does and does not show

- The labels were written by the author. The set is small (8 resumes, one job description), so these numbers are a smoke test, not a general accuracy figure.
- The numbers depend on the model. See the note at the top for which model produced them.
- Weak cases include a keyword stuffer, a wrong-field resume, a resume with an instruction aimed at the reviewer, and a fluent resume with no concrete work.
- Every full report is in `evals/results/latest.json`. One full Markdown report is in `evals/results/sample_report.md`.

Run it again with `python -m evals.run --repeats 2`.
