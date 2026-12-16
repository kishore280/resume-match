import { useCallback, useEffect, useRef, useState } from "react";
import { fetchHealth, fetchSamples, scoreStream } from "./api";
import { Failure } from "./components/Failure";
import { Intake } from "./components/Intake";
import { Progress } from "./components/Progress";
import { ReportView } from "./components/ReportView";
import { announcement, buildRows, upsert, type TrackedStep } from "./progress";
import type { Health, Report, Sample, ScoreInput } from "./types";

type Backend = { kind: "loading" } | { kind: "ready"; health: Health } | { kind: "unavailable"; message: string };

type Run =
  | { kind: "idle" }
  | { kind: "running"; steps: TrackedStep[]; startedAt: number }
  | { kind: "done"; report: Report; markdown: string; steps: TrackedStep[]; seconds: number }
  | { kind: "failed"; message: string; steps: TrackedStep[] };

const messageOf = (e: unknown) => (e instanceof Error ? e.message : "Something went wrong.");

export function App() {
  const [backend, setBackend] = useState<Backend>({ kind: "loading" });
  const [samples, setSamples] = useState<Sample[]>([]);
  const [run, setRun] = useState<Run>({ kind: "idle" });
  const [announce, setAnnounce] = useState("");
  const abort = useRef<AbortController | null>(null);
  const lastInput = useRef<ScoreInput | null>(null);

  useEffect(() => {
    fetchHealth()
      .then((health) => setBackend({ kind: "ready", health }))
      .catch((e: unknown) => setBackend({ kind: "unavailable", message: messageOf(e) }));
    fetchSamples()
      .then(setSamples)
      .catch(() => setSamples([]));
  }, []);

  const score = useCallback(async (input: ScoreInput) => {
    abort.current?.abort();
    const controller = new AbortController();
    abort.current = controller;
    lastInput.current = input;
    const startedAt = Date.now();
    let steps: TrackedStep[] = [];
    const show = () => setRun({ kind: "running", steps, startedAt });
    show();
    try {
      for await (const event of scoreStream(input, controller.signal)) {
        if (event.type === "step") {
          steps = upsert(steps, event.step, Date.now());
          setAnnounce(announcement(event.step) ?? "");
          show();
        } else if (event.type === "report") {
          const seconds = (Date.now() - startedAt) / 1000;
          setRun({ kind: "done", report: event.report, markdown: event.markdown, steps, seconds });
          setAnnounce(
            `Report ready. ${event.report.decision.label.replace("_", " ")}, ${event.report.scorecard.total} out of 100.`,
          );
        } else {
          setRun({ kind: "failed", message: event.message, steps });
        }
      }
    } catch (e) {
      if (!controller.signal.aborted) setRun({ kind: "failed", message: messageOf(e), steps });
    }
  }, []);

  const cancel = () => {
    abort.current?.abort();
    setRun({ kind: "idle" });
    setAnnounce("Scoring canceled.");
  };

  const retry = () => {
    if (lastInput.current) void score(lastInput.current);
  };

  return (
    <div className="shell">
      <p className="sr-only" role="status" aria-live="polite" aria-atomic="true">
        {announce}
      </p>
      <header className="masthead">
        <div>
          <p className="eyebrow">Hiring intelligence</p>
          <h1 className="title">Resume match</h1>
        </div>
        <p className="models">
          {backend.kind === "ready" && (
            <>
              <span>Fast model {backend.health.fast}</span>
              <span>Strong model {backend.health.strong}</span>
            </>
          )}
        </p>
      </header>

      {backend.kind === "loading" && (
        <p className="waking" role="status">
          Connecting to the server. A free server can take a minute to wake up.
        </p>
      )}

      {backend.kind === "unavailable" && (
        <p className="banner" role="alert">
          {backend.message}
        </p>
      )}

      <main className="layout">
        <Intake samples={samples} busy={run.kind === "running"} onSubmit={score} />
        <div className="result">
          {run.kind === "idle" && (
            <div className="empty">
              <p className="empty-title">No case open.</p>
              <p>
                Load the sample job description and a sample resume, then score. The report shows the score, the evidence for
                every claim, and what to ask in the interview.
              </p>
            </div>
          )}
          {run.kind === "running" && <Progress rows={buildRows(run.steps, false)} startedAt={run.startedAt} onCancel={cancel} />}
          {run.kind === "failed" && <Failure message={run.message} rows={buildRows(run.steps, true)} onRetry={retry} />}
          {run.kind === "done" && (
            <ReportView report={run.report} markdown={run.markdown} steps={run.steps} seconds={run.seconds} />
          )}
        </div>
      </main>
    </div>
  );
}
