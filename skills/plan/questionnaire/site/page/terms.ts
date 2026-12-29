export type Segment = string | { term: string; definition: string };

const escape = (text: string) => text.replaceAll(/[.*+?^${}()|[\]\\]/gu, String.raw`\$&`);

/** Splits out the first mention of each known term, longest names first so "Report answer" beats "Report". */
export function splitTerms(text: string, terms: Record<string, string>): Segment[] {
  const names = Object.keys(terms).toSorted((a, b) => b.length - a.length);

  if (names.length === 0) return [text];
  const pattern = new RegExp(`(?<![\\w-])(${names.map((name) => escape(name)).join("|")})(?![\\w-])`, "gu");
  const used = new Set<string>();
  const segments: Segment[] = [];
  let last = 0;

  for (const match of text.matchAll(pattern)) {
    const term = match[1]!;

    if (used.has(term)) continue;
    used.add(term);

    if (match.index > last) segments.push(text.slice(last, match.index));
    segments.push({ term, definition: terms[term]! });
    last = match.index + term.length;
  }

  if (last < text.length) segments.push(text.slice(last));

  return segments;
}
