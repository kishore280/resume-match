import { describe, expect, it } from "vitest";
import { announcement, buildRows, summarize, upsert, type TrackedStep } from "./progress";
import type { Step } from "./types";

const step = (name: Step["name"], state: Step["state"], detail = "", seconds: number | null = null): Step => ({
  name,
  state,
  detail,
  seconds,
});

describe("buildRows", () => {
  it("lists the whole plan as pending before anything starts", () => {
    const rows = buildRows([], false);
    expect(rows).toHaveLength(7);
    expect(rows.every((r) => r.status === "pending")).toBe(true);
  });

  it("shows a running step with its start time and finished steps with their outcome", () => {
    const steps: TrackedStep[] = [
      { step: step("read", "done", "1,840 characters", 0.1), at: 10 },
      { step: step("redact", "running"), at: 20 },
    ];
    const [read, redact, parseJd] = buildRows(steps, false);
    expect(read).toMatchObject({ status: "done", detail: "1,840 characters", seconds: 0.1 });
    expect(redact).toMatchObject({ status: "running", startedAt: 20 });
    expect(parseJd?.status).toBe("pending");
  });

  it("marks later steps as skipped once the run ended with a failure", () => {
    const steps: TrackedStep[] = [
      { step: step("read", "done"), at: 1 },
      { step: step("redact", "done"), at: 2 },
      { step: step("parse_jd", "failed", "The model is rate-limited."), at: 3 },
      { step: step("parse_resume", "running"), at: 3 },
    ];
    const statuses = Object.fromEntries(buildRows(steps, true).map((r) => [r.name, r.status]));
    expect(statuses).toMatchObject({
      parse_jd: "failed",
      parse_resume: "skipped",
      judge: "skipped",
      verify: "skipped",
      score: "skipped",
    });
  });
});

describe("summarize", () => {
  it("names only the segments that are present, in a fixed order", () => {
    const steps: TrackedStep[] = [
      { step: step("read", "done"), at: 1 },
      { step: step("redact", "done"), at: 1 },
      { step: step("parse_jd", "running"), at: 1 },
    ];
    expect(summarize(buildRows(steps, false))).toBe("2 done · 1 running · 4 waiting");
    expect(summarize(buildRows([{ step: step("read", "failed"), at: 1 }], true))).toBe("1 failed · 6 skipped");
  });
});

describe("upsert", () => {
  it("replaces a step by name and keeps the time it started", () => {
    const started = upsert([], step("judge", "running"), 100);
    const finished = upsert(started, step("judge", "done", "9 judged", 4.2), 150);
    expect(finished).toHaveLength(1);
    expect(finished[0]).toMatchObject({ at: 100, step: { state: "done" } });
  });
});

describe("announcement", () => {
  it("speaks only for the start and for failures", () => {
    expect(announcement(step("read", "running"))).toBe("Scoring started.");
    expect(announcement(step("redact", "done"))).toBeNull();
    expect(announcement(step("judge", "failed", "Timed out."))).toBe(
      "Failed: Judge each requirement against the resume. Timed out.",
    );
  });
});
