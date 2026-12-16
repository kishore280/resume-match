import type { Label, Level } from "./types";

export const LABEL_TEXT: Record<Label, string> = {
  shortlist: "Shortlist",
  human_review: "Human review",
  hold: "Hold",
  reject: "Reject",
};

export const LEVEL_TEXT: Record<Level, string> = {
  demonstrated: "Demonstrated",
  partial: "Partial",
  mentioned_only: "Keyword only",
  absent: "Not shown",
  unclear: "Unclear",
};

export const COMPONENT_ORDER = ["must_have", "experience", "domain", "impact", "nice_to_have", "stability"] as const;

export const COMPONENT_TEXT: Record<(typeof COMPONENT_ORDER)[number], string> = {
  must_have: "Must-have skills",
  experience: "Relevant experience",
  domain: "Domain fit",
  impact: "Evidence of impact",
  nice_to_have: "Nice-to-have",
  stability: "Stability",
};
