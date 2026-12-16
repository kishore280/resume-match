import type { Step, StepName } from "./types";

export const PLAN: readonly { name: StepName; label: string; parallel: boolean }[] = [
  { name: "read", label: "Read the resume file", parallel: false },
  { name: "redact", label: "Remove personal details", parallel: false },
  { name: "parse_jd", label: "Read the job description", parallel: true },
  { name: "parse_resume", label: "Structure the resume", parallel: true },
  { name: "judge", label: "Judge each requirement against the resume", parallel: false },
  { name: "verify", label: "Check every quote against the resume", parallel: false },
  { name: "score", label: "Compute the score and recommendation", parallel: false },
];

export interface TrackedStep {
  step: Step;
  at: number;
}

export type RowStatus = "pending" | "running" | "done" | "failed" | "skipped";

export interface Row {
  name: StepName;
  label: string;
  parallel: boolean;
  status: RowStatus;
  detail: string;
  seconds: number | null;
  startedAt: number | null;
}

export function upsert(steps: TrackedStep[], step: Step, at: number): TrackedStep[] {
  const kept = steps.filter((t) => t.step.name !== step.name);
  const previous = steps.find((t) => t.step.name === step.name);
  return [...kept, { step, at: step.state === "running" ? at : (previous?.at ?? at) }];
}

export function buildRows(steps: TrackedStep[], ended: boolean): Row[] {
  const byName = new Map(steps.map((t) => [t.step.name, t]));
  return PLAN.map(({ name, label, parallel }) => {
    const tracked = byName.get(name);
    const state = tracked?.step.state;
    const status: RowStatus = state ?? (ended ? "skipped" : "pending");
    return {
      name,
      label,
      parallel,
      status: state === "running" && ended ? "skipped" : status,
      detail: tracked?.step.detail ?? "",
      seconds: tracked?.step.seconds ?? null,
      startedAt: state === "running" ? (tracked?.at ?? null) : null,
    };
  });
}

const SEGMENTS: readonly [RowStatus, string][] = [
  ["done", "done"],
  ["running", "running"],
  ["pending", "waiting"],
  ["failed", "failed"],
  ["skipped", "skipped"],
];

export function summarize(rows: Row[]): string {
  const counts = new Map<RowStatus, number>();
  for (const r of rows) counts.set(r.status, (counts.get(r.status) ?? 0) + 1);
  return SEGMENTS.flatMap(([status, word]) => {
    const n = counts.get(status) ?? 0;
    return n > 0 ? [`${n} ${word}`] : [];
  }).join(" · ");
}

export function announcement(step: Step): string | null {
  if (step.state === "failed") return `Failed: ${PLAN.find((p) => p.name === step.name)?.label}. ${step.detail}`;
  if (step.name === "read" && step.state === "running") return "Scoring started.";
  return null;
}
