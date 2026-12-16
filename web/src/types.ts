import type { components } from "./schema";

type Schemas = components["schemas"];

export type Report = Schemas["Report"];
export type Sample = Schemas["Sample"];
export type Health = Schemas["Health"];
export type Step = Schemas["Step"];
export type StepName = Step["name"];
export type ScoreEvent = Schemas["StepEvent"] | Schemas["ReportEvent"] | Schemas["ErrorEvent"];
export type Label = Report["decision"]["label"];
export type Level = Report["judgment"]["req_matches"][number]["level"];

export interface ScoreInput {
  jd: string;
  name: string;
  resume: { kind: "text"; text: string } | { kind: "file"; file: File };
}
