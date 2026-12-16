import { describe, expect, it } from "vitest";
import { findRanges, splitRedactions, toPieces } from "./highlight";

describe("findRanges", () => {
  it("matches across line breaks and case", () => {
    const text = "Built an evaluation\nharness with 400 tickets.";
    const [range] = findRanges(text, ["built an EVALUATION harness"]);
    expect(range && text.slice(range.start, range.end)).toBe("Built an evaluation\nharness");
  });

  it("escapes regex characters in a quote", () => {
    expect(findRanges("Cut cost by 45% (LLM).", ["45% (LLM)"])).toHaveLength(1);
  });

  it("skips a quote that is not in the text", () => {
    expect(findRanges("nothing here", ["Led a team of 50"])).toEqual([]);
  });

  it("drops a range that overlaps an earlier one", () => {
    expect(findRanges("alpha beta gamma", ["alpha beta", "beta gamma"])).toHaveLength(1);
  });
});

describe("toPieces", () => {
  it("covers the whole text in order", () => {
    const text = "one two three";
    const pieces = toPieces(text, findRanges(text, ["two"]));
    expect(pieces.map((p) => p.text).join("")).toBe(text);
    expect(pieces.find((p) => p.quote)?.text).toBe("two");
  });
});

describe("splitRedactions", () => {
  it("separates redaction tokens from the text", () => {
    expect(splitRedactions("[NAME] built agents at [LINK]")).toEqual([
      { text: "[NAME]", redacted: true },
      { text: " built agents at ", redacted: false },
      { text: "[LINK]", redacted: true },
    ]);
  });
});
