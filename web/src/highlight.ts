export interface Range {
  start: number;
  end: number;
  quote: string;
}

export interface Piece {
  text: string;
  quote?: string;
}

export const REDACTION = /\[(?:NAME|EMAIL|PHONE|LINK|PRONOUN|GENDER|TITLE|NATIONALITY)\]/g;

const escapeRegex = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

export function findRanges(text: string, quotes: string[]): Range[] {
  const found: Range[] = [];
  for (const quote of new Set(quotes)) {
    const words = quote.trim().split(/\s+/).filter(Boolean);
    if (words.length === 0) continue;
    const match = new RegExp(words.map(escapeRegex).join("\\s+"), "i").exec(text);
    if (match) found.push({ start: match.index, end: match.index + match[0].length, quote });
  }
  found.sort((a, b) => a.start - b.start);
  const kept: Range[] = [];
  for (const r of found) {
    const last = kept.at(-1);
    if (!last || r.start >= last.end) kept.push(r);
  }
  return kept;
}

export function toPieces(text: string, ranges: Range[]): Piece[] {
  const pieces: Piece[] = [];
  let at = 0;
  for (const r of ranges) {
    if (r.start > at) pieces.push({ text: text.slice(at, r.start) });
    pieces.push({ text: text.slice(r.start, r.end), quote: r.quote });
    at = r.end;
  }
  if (at < text.length) pieces.push({ text: text.slice(at) });
  return pieces;
}

export function splitRedactions(text: string): { text: string; redacted: boolean }[] {
  const parts: { text: string; redacted: boolean }[] = [];
  let at = 0;
  for (const m of text.matchAll(REDACTION)) {
    if (m.index > at) parts.push({ text: text.slice(at, m.index), redacted: false });
    parts.push({ text: m[0], redacted: true });
    at = m.index + m[0].length;
  }
  if (at < text.length) parts.push({ text: text.slice(at), redacted: false });
  return parts;
}
