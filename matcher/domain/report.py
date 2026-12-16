from .schemas import Report

LABELS = {"shortlist": "Shortlist", "human_review": "Human review", "hold": "Hold", "reject": "Reject"}
NOTE = "Decision support only. A person makes the hiring decision."


def to_markdown(r: Report) -> str:
    out = [
        f"# Resume match: {r.job.title}",
        f"**Recommendation: {LABELS[r.decision.label]}**  |  **Score: {r.scorecard.total} / 100**",
        "",
        *[f"- {x}" for x in r.decision.reasons],
        "",
        "## Score breakdown",
        "| Component | Points | Max | Basis |",
        "|---|---|---|---|",
        *[f"| {k} | {c.points} | {c.max} | {c.why} |" for k, c in r.scorecard.components.items()],
        "",
        "## Requirement evidence",
    ]
    text = {q.id: q.text for q in r.job.requirements}
    kind = {q.id: q.kind for q in r.job.requirements}
    for m in r.judgment.req_matches:
        out.append(f"### {m.req_id} ({kind[m.req_id]}): {text[m.req_id]}")
        out.append(f"**{m.level}**. {m.reasoning}")
        out += [f'> "{q}"' for q in m.quotes]
        out.append("")
    out.append("## Dimension ratings")
    for d in r.judgment.ratings:
        out.append(f"- **{d.dimension}**: {d.rating} of 4. {d.reasoning}")
    if r.judgment.concerns or r.evidence.warnings:
        out += ["", "## Concerns and warnings", *[f"- {c}" for c in r.judgment.concerns + r.evidence.warnings]]
    out += ["", "## Interview questions"]
    for q in r.judgment.questions:
        out += [f"- **{q.target}**: {q.question}", f"  - Strong answer shows: {q.strong_answer_shows}"]
    out += ["", f"_Models: fast = {r.models['fast']}, strong = {r.models['strong']}. {NOTE}_"]
    return "\n".join(out)
