import { LEVEL_TEXT } from "../labels";
import type { Report } from "../types";

interface Props {
  report: Report;
  active: string | null;
  onPick: (quote: string) => void;
}

function Quotes({ quotes, active, onPick }: { quotes: string[]; active: string | null; onPick: (q: string) => void }) {
  return (
    <>
      {quotes.map((q) => (
        <button key={q} type="button" className={q === active ? "quote on" : "quote"} onClick={() => onPick(q)}>
          {q}
        </button>
      ))}
    </>
  );
}

export function Evidence({ report, active, onPick }: Props) {
  const requirements = new Map(report.job.requirements.map((r) => [r.id, r]));
  const disagreements = new Set(report.evidence.disagreements.map((d) => d.req_id));

  return (
    <section className="evidence">
      <h2 className="eyebrow">Evidence by requirement</h2>
      {report.judgment.req_matches.map((m) => {
        const req = requirements.get(m.req_id);
        if (!req) return null;
        return (
          <article className={`card level-${m.level}`} key={m.req_id}>
            <header>
              <span className={`pill ${req.kind}`}>{req.kind === "must" ? "Must" : "Nice"}</span>
              {req.hard_constraint && <span className="pill hard">Hard</span>}
              <span className={`level ${m.level}`}>{LEVEL_TEXT[m.level]}</span>
            </header>
            <h3>{req.text}</h3>
            <p className="why">{m.reasoning}</p>
            <Quotes quotes={m.quotes} active={active} onPick={onPick} />
            {disagreements.has(m.req_id) && <p className="flag">A plain keyword search disagrees with this level.</p>}
          </article>
        );
      })}

      <h2 className="eyebrow">Dimension notes</h2>
      {report.judgment.ratings.map((d) => (
        <article className="card dim" key={d.dimension}>
          <header>
            <span className="pill">{d.dimension}</span>
            <span className="level">{d.rating} of 4</span>
          </header>
          <p className="why">{d.reasoning}</p>
          <Quotes quotes={d.quotes} active={active} onPick={onPick} />
        </article>
      ))}
    </section>
  );
}
