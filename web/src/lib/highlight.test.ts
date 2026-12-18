import { describe, expect, it } from "vitest";
import { segmentText } from "./highlight";

describe("segmentText", () => {
  const text = "Article 2\nThe Customer shall pay.\nThe Supplier may terminate.";

  it("splits the text around each quote and keeps every character", () => {
    const segments = segmentText(text, ["The Supplier may terminate.", "The Customer shall pay."]);
    expect(segments.map((s) => s.text).join("")).toBe(text);
    expect(segments.filter((s) => s.itemIndex !== null).map((s) => s.itemIndex)).toEqual([1, 0]);
  });

  it("ignores case, extra spaces, line breaks and curly apostrophes", () => {
    const segments = segmentText("the customer's\n  fee is due", ["The Customer’s fee"]);
    expect(segments[0]).toEqual({ text: "the customer's\n  fee", itemIndex: 0 });
  });

  it("skips quotes that are not in the text", () => {
    expect(segmentText(text, ["Invented sentence"])).toEqual([{ text, itemIndex: null }]);
  });
});
