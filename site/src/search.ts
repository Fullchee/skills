import type { Skill } from "../scripts/skills-data";

type Searchable = Pick<Skill, "name" | "text">;

// Every word in the query must appear somewhere in the skill's name or text.
export function matchesQuery(skill: Searchable, query: string): boolean {
  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  const haystack = `${skill.name} ${skill.text}`.toLowerCase();
  return words.every((word) => haystack.includes(word));
}

export function snippet(skill: Searchable, query: string, radius = 40): string | null {
  const word = query.toLowerCase().split(/\s+/).find(Boolean);
  if (!word || skill.name.includes(word)) return null;
  const at = skill.text.toLowerCase().indexOf(word);
  if (at < 0) return null;
  const start = Math.max(0, at - radius);
  const end = Math.min(skill.text.length, at + word.length + radius);
  return `${start > 0 ? "…" : ""}${skill.text.slice(start, end)}${end < skill.text.length ? "…" : ""}`;
}
