import { Marked, type Token } from "marked";

export const PHASES = ["plan", "build", "verify", "review", "ship", "meta"] as const;
export type Phase = (typeof PHASES)[number];

export const REPO_URL = "https://github.com/Fullchee/skills";
const BLOB_URL = `${REPO_URL}/blob/main/`;

export interface SkillSource {
  phase: Phase;
  name: string;
  source: string;
  files: string[];
}

export interface Skill {
  name: string;
  phase: Phase;
  description: string;
  summary: string;
  argumentHint: string | null;
  userInvocable: boolean;
  humanOnly: boolean;
  path: string;
  files: string[];
  html: string;
  text: string;
  uses: string[];
  usedBy: string[];
}

export function splitFrontmatter(source: string): { data: Record<string, unknown>; body: string } {
  const match = /^---\r?\n([\s\S]*?)\r?\n---\r?\n?/.exec(source);
  if (!match) return { data: {}, body: source };
  const data = (Bun.YAML.parse(match[1]) ?? {}) as Record<string, unknown>;
  return { data, body: source.slice(match[0].length) };
}

function escapeRegExp(text: string): string {
  return text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

// A skill names another as `name`, `/name`, a bare /name command, or a path to its SKILL.md.
export function findUses(body: string, self: string, names: string[]): string[] {
  return names.filter((name) => {
    if (name === self) return false;
    const n = escapeRegExp(name);
    const pattern = new RegExp(
      `\`/?${n}\`|(?<![\\w./-])/${n}(?![\\w-])|(?<![\\w-])${n}/SKILL\\.md`,
    );
    return pattern.test(body);
  });
}

// Relative links point into the repo: a sibling SKILL.md becomes a site page, anything else a GitHub page.
export function rewriteHref(href: string, skillDir: string, names: Set<string>): string {
  if (/^([a-z][a-z0-9+.-]*:|#|\/\/)/i.test(href)) return href;
  const resolved = new URL(href, `https://repo/${skillDir}/`);
  const repoPath = decodeURIComponent(resolved.pathname.slice(1));
  const skillPage = /^skills\/[^/]+\/([^/]+)\/SKILL\.md$/.exec(repoPath);
  if (skillPage && names.has(skillPage[1])) return `#/skill/${skillPage[1]}`;
  return `${BLOB_URL}${repoPath}${resolved.hash}`;
}

export function renderMarkdown(body: string, skillDir: string, names: Set<string>): string {
  const marked = new Marked({
    gfm: true,
    walkTokens(token: Token) {
      if (token.type === "link" || token.type === "image") {
        token.href = rewriteHref(token.href, skillDir, names);
      }
    },
  });
  return marked.parse(body, { async: false });
}

// A sentence ends at . ! or ? before a capital letter, so "e.g. a PR" stays whole.
export function firstSentence(text: string): string {
  const match = /^.*?[.!?](?=\s+[A-Z]|$)/s.exec(text);
  return match ? match[0] : text;
}

function plainText(markdown: string): string {
  return markdown
    .replace(/[`*_#>|[\]()-]+/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

export function buildSkills(sources: SkillSource[]): Skill[] {
  const sorted = [...sources].sort(
    (a, b) => PHASES.indexOf(a.phase) - PHASES.indexOf(b.phase) || a.name.localeCompare(b.name),
  );
  const names = sorted.map((s) => s.name);
  const nameSet = new Set(names);

  const skills: Skill[] = sorted.map(({ phase, name, source, files }) => {
    const { data, body } = splitFrontmatter(source);
    const dir = `skills/${phase}/${name}`;
    const description = String(data.description ?? "");
    return {
      name,
      phase,
      description,
      summary: firstSentence(description),
      argumentHint: typeof data["argument-hint"] === "string" ? data["argument-hint"] : null,
      userInvocable: data["user-invocable"] !== false,
      humanOnly: data["disable-model-invocation"] === true,
      path: `${dir}/SKILL.md`,
      files: files.map((file) => `${dir}/${file}`),
      html: renderMarkdown(body, dir, nameSet),
      text: plainText(`${description} ${body}`),
      uses: findUses(body, name, names),
      usedBy: [],
    };
  });

  const byName = new Map(skills.map((s) => [s.name, s]));
  for (const skill of skills) {
    for (const used of skill.uses) byName.get(used)?.usedBy.push(skill.name);
  }
  return skills;
}
