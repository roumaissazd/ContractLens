/** Find where each extracted quote sits in the contract text, so it can be highlighted. */

export interface Segment {
  text: string;
  itemIndex: number | null; // index of the item whose quote this segment is, or null
}

function quotePattern(quote: string): RegExp | null {
  const words = quote
    .trim()
    .replace(/[.;:]+$/, "")
    .split(/\s+/)
    .filter(Boolean)
    .map((word) => word.replace(/[.*+?^${}()|[\]\\]/g, "\\$&").replace(/['’]/g, "['’]"));
  return words.length ? new RegExp(words.join("\\s+"), "i") : null;
}

export function segmentText(text: string, quotes: string[]): Segment[] {
  const ranges: { start: number; end: number; itemIndex: number }[] = [];
  quotes.forEach((quote, itemIndex) => {
    const pattern = quotePattern(quote);
    const match = pattern ? pattern.exec(text) : null;
    if (!match) return;
    const start = match.index;
    const end = start + match[0].length;
    if (ranges.some((r) => start < r.end && end > r.start)) return; // ignore overlaps
    ranges.push({ start, end, itemIndex });
  });
  ranges.sort((a, b) => a.start - b.start);

  const segments: Segment[] = [];
  let cursor = 0;
  for (const range of ranges) {
    if (range.start > cursor) segments.push({ text: text.slice(cursor, range.start), itemIndex: null });
    segments.push({ text: text.slice(range.start, range.end), itemIndex: range.itemIndex });
    cursor = range.end;
  }
  if (cursor < text.length) segments.push({ text: text.slice(cursor), itemIndex: null });
  return segments;
}
