import { COMPONENT_ORDER, COMPONENT_TEXT, LABEL_TEXT } from "../labels";
import type { Report } from "../types";

export function Verdict({ report }: { report: Report }) {
  const { decision, scorecard } = report;
  return (
    <section className="verdict">
      <div className="verdict-top">
        <div className="score" aria-label={`Score ${scorecard.total} out of 100`}>
          <span className="score-num">{scorecard.total}</span>
          <span className="score-of">/ 100</span>
        </div>
        <div className="verdict-body">
          <p className={`stamp ${decision.label}`}>{LABEL_TEXT[decision.label]}</p>
          <ul className="reasons">
            {decision.reasons.map((r) => (
              <li key={r}>{r}</li>
            ))}
          </ul>
        </div>
      </div>

      <dl className="breakdown">
        {COMPONENT_ORDER.map((key) => {
          const c = scorecard.components[key];
          if (!c) return null;
          const filled = c.max > 0 ? (c.points / c.max) * 100 : 0;
          return (
            <div className="row" key={key}>
              <dt>{COMPONENT_TEXT[key]}</dt>
              <dd>
                <span className="bar" role="img" aria-label={`${c.points} of ${c.max}`}>
                  <span style={{ width: `${filled}%` }} />
                </span>
                <span className="pts">{c.max > 0 ? `${c.points} / ${c.max}` : "n/a"}</span>
                <span className="basis">{c.why}</span>
              </dd>
            </div>
          );
        })}
      </dl>
    </section>
  );
}
