# Evaluation history

Same 8 cases, same labels, 2 runs each, Claude Haiku (reading) and Sonnet (judging) through the Claude Code CLI.
The labels were never changed between runs. Only the decision rules and one prompt changed.

| Run | What changed | Decision matches the label | Strong shortlisted | False shortlists | Identity swap |
|---|---|---|---|---|---|
| 1 | Original rules | 81% (13 of 16) | 67% | 0 of 8 | passed (gap 1, noise 2) |
| 2 | A requirement the resume does not show (like a location) goes to human review only when the score is 50 or more | 69% (11 of 16) | 17% | 0 of 8 | passed (gap 1, noise 1) |
| 3 | Facts a resume rarely states (location, work authorization, notice period) are no longer scored as skills and no longer block a shortlist. They show as "Confirm before the interview" notes. The job-description prompt now says which requirements are those facts. | **94% (15 of 16)** | 67% | 0 of 8 | passed (gap 4.5, noise 7) |

Raw results: `evals/results/run1_before_decision_fix.json`, `evals/results/run2_after_first_fix.json`, `evals/results/latest.json` (run 3).

## What each run taught

- **Run 1.** Three weak resumes (scores 11, 19 and 30) went to human review because a "hard requirement not shown" rule fired even though they failed on the score.
- **Run 2.** My first fix was too small. The job-description step sometimes turned "Bengaluru, hybrid" into an ordinary must-have. A resume rarely states a location, so strong candidates (score 86) were held back. The cause was in how the requirement was classified, not in the decision rule.
- **Run 3.** Moving location-type facts out of the scored requirements fixed it. Strong resumes shortlist again, and weak ones are rejected.

## Open misses and limits

- `partial_fit` (2 years of experience, a side-project chatbot, no evaluation or production work) is labeled "hold or human_review". The system rejects it in one of two runs (score 31) and sends it to human review in the other. A reject at about 30 points is defensible, and the label may have been too generous. I did not change the label.
- `strong_paraphrased` goes to human review in all runs because the plain keyword check cannot see synonyms. That is the safe direction and is inside the allowed labels.
- The scores vary from run to run, mostly because the job description is read slightly differently each time. The spread was about 3 points on average.
- 8 hand-written resumes and one job description is a smoke test. It is not a general accuracy figure.
- The live demo uses a smaller free model. Its accuracy has **not** been measured, because the free daily quota was used up. `python -m evals.run --repeats 1` measures it, and it needs about 24 model calls.
