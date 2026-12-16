import { useEffect, useState } from "react";
import type { Row, RowStatus } from "../progress";
import { summarize } from "../progress";

const STATUS_TEXT: Record<RowStatus, string> = {
  pending: "Waiting",
  running: "Running",
  done: "Done",
  failed: "Failed",
  skipped: "Skipped",
};

const SLOW_AFTER_S = 20;

function useNow(active: boolean): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!active) return;
    const id = setInterval(() => setNow(Date.now()), 250);
    return () => clearInterval(id);
  }, [active]);
  return now;
}

export function StepList({ rows }: { rows: Row[] }) {
  const now = useNow(rows.some((r) => r.status === "running"));
  return (
    <ol className="steps" aria-label="Processing steps">
      {rows.map((r) => {
        const live = r.startedAt !== null ? (now - r.startedAt) / 1000 : null;
        const seconds = r.seconds ?? live;
        return (
          <li key={r.name} className={`step ${r.status}${r.parallel ? " parallel" : ""}`}>
            <span className="step-icon" aria-hidden="true" />
            <span className="step-main">
              <span className="step-label">
                {r.label}
                <span className="sr-only">. {STATUS_TEXT[r.status]}.</span>
              </span>
              {r.detail && <span className="step-detail">{r.detail}</span>}
              {r.status === "running" && live !== null && live > SLOW_AFTER_S && (
                <span className="step-detail slow">Still waiting for the model. Free hosted models can take minutes.</span>
              )}
            </span>
            {seconds !== null && seconds >= 0.1 && <span className="step-time">{seconds.toFixed(1)} s</span>}
          </li>
        );
      })}
    </ol>
  );
}

interface Props {
  rows: Row[];
  startedAt: number;
  onCancel: () => void;
}

export function Progress({ rows, startedAt, onCancel }: Props) {
  const elapsed = (useNow(true) - startedAt) / 1000;
  return (
    <section className="progress">
      <header className="progress-head">
        <h2 className="eyebrow">Working on it</h2>
        <p className="progress-sum">
          {summarize(rows)} · {Math.floor(elapsed)} s
        </p>
      </header>
      <StepList rows={rows} />
      <button type="button" className="cancel" onClick={onCancel}>
        Cancel
      </button>
    </section>
  );
}
