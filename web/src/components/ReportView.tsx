import { useMemo, useState } from "react";
import { buildRows, summarize, type TrackedStep } from "../progress";
import type { Report } from "../types";
import { StepList } from "./Progress";
import { Evidence } from "./Evidence";
import { ResumeView } from "./ResumeView";
import { Verdict } from "./Verdict";

interface Props {
  report: Report;
  markdown: string;
  steps: TrackedStep[];
  seconds: number;
}

function download(filename: string, content: string, type: string) {
  const url = URL.createObjectURL(new Blob([content], { type }));
  const a = Object.assign(document.createElement("a"), { href: url, download: filename });
  a.click();
  URL.revokeObjectURL(url);
}

export function ReportView({ report, markdown, steps, seconds }: Props) {
  const rows = buildRows(steps, true);
  const removed = rows.find((r) => r.name === "redact")?.detail;
  const [active, setActive] = useState<string | null>(null);
  const quotes = useMemo(
    () => [...report.judgment.req_matches.flatMap((m) => m.quotes), ...report.judgment.ratings.flatMap((r) => r.quotes)],
    [report],
  );
  const notes = [...report.judgment.concerns, ...report.evidence.warnings];

  return (
    <div className="report">
      <header className="report-head">
        <div>
          <p className="eyebrow">Recommendation for</p>
          <h1>{report.job.title}</h1>
        </div>
        <div className="downloads">
          <button type="button" onClick={() => download("match_report.md", markdown, "text/markdown")}>
            Markdown
          </button>
          <button
            type="button"
            onClick={() => download("match_report.json", JSON.stringify(report, null, 2), "application/json")}
          >
            JSON
          </button>
        </div>
      </header>

      <Verdict report={report} />

      {notes.length > 0 && (
        <section className="notes">
          <h2 className="eyebrow">Check before you decide</h2>
          <ul>
            {notes.map((n) => (
              <li key={n}>{n}</li>
            ))}
          </ul>
        </section>
      )}

      <details className="process">
        <summary>
          How this was processed. {Math.round(seconds)} s. {removed}
        </summary>
        <p className="process-sum">{summarize(rows)}</p>
        <StepList rows={rows} />
      </details>

      <div className="split">
        <Evidence report={report} active={active} onPick={setActive} />
        <ResumeView text={report.redacted_resume} quotes={quotes} active={active} />
      </div>

      <section className="questions">
        <h2 className="eyebrow">Interview questions</h2>
        <ol>
          {report.judgment.questions.map((q) => (
            <li key={q.question}>
              <p className="q">{q.question}</p>
              <p className="a">A strong answer shows {q.strong_answer_shows}</p>
            </li>
          ))}
        </ol>
      </section>

      <details className="profile">
        <summary>Extracted profile. Check this before you trust the score.</summary>
        <pre>{JSON.stringify(report.profile, null, 2)}</pre>
      </details>

      <p className="foot">
        Fast model {report.models.fast}. Strong model {report.models.strong}. Decision support only. A person makes the
        hiring decision.
      </p>
    </div>
  );
}
