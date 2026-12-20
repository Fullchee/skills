import { describe, expect, test } from "bun:test";
import { buildSkills, findUses, firstSentence, rewriteHref, splitFrontmatter } from "./skills-data";

const names = ["review-pr", "push-fixes", "url", "tdd"];

describe("splitFrontmatter", () => {
  test("parses quoted descriptions that contain a hash", () => {
    const { data, body } = splitFrontmatter('---\nname: x\ndescription: "Ask #devteam"\n---\n# Body\n');
    expect(data.description).toBe("Ask #devteam");
    expect(body).toBe("# Body\n");
  });

  test("returns the whole source when there is no frontmatter", () => {
    expect(splitFrontmatter("# Body").body).toBe("# Body");
  });
});

describe("findUses", () => {
  test("finds backticked names, slash commands and SKILL.md paths", () => {
    expect(findUses("Read `push-fixes` first.", "review-pr", names)).toEqual(["push-fixes"]);
    expect(findUses("Then run /tdd.", "review-pr", names)).toEqual(["tdd"]);
    expect(findUses("See ../push-fixes/SKILL.md", "review-pr", names)).toEqual(["push-fixes"]);
  });

  test("ignores the skill itself, longer names and path segments", () => {
    expect(findUses("Run `/review-pr`.", "review-pr", names)).toEqual([]);
    expect(findUses("Run /review-pr-no-changes.", "push-fixes", names)).toEqual([]);
    expect(findUses("Open localhost:3000/url/page and the url field.", "tdd", names)).toEqual([]);
  });
});

describe("rewriteHref", () => {
  const known = new Set(names);

  test("links a sibling skill to its site page", () => {
    expect(rewriteHref("../push-fixes/SKILL.md", "skills/review/review-pr", known)).toBe(
      "#/skill/push-fixes",
    );
  });

  test("links other repo files to GitHub, keeping the anchor", () => {
    expect(rewriteHref("rules/style.md#naming", "skills/review/review-pr", known)).toBe(
      "https://github.com/Fullchee/skills/blob/main/skills/review/review-pr/rules/style.md#naming",
    );
  });

  test("leaves absolute URLs and anchors alone", () => {
    expect(rewriteHref("https://example.com", "skills/a/b", known)).toBe("https://example.com");
    expect(rewriteHref("#steps", "skills/a/b", known)).toBe("#steps");
  });
});

describe("buildSkills", () => {
  test("orders by phase, then name, and links usedBy back to uses", () => {
    const skills = buildSkills([
      { phase: "review", name: "review-pr", source: "---\nname: review-pr\n---\nRead `push-fixes`.", files: [] },
      { phase: "review", name: "push-fixes", source: "---\nname: push-fixes\n---\nRules.", files: [] },
      { phase: "build", name: "tdd", source: "---\nname: tdd\nuser-invocable: false\n---\n", files: ["tests.md"] },
    ]);
    expect(skills.map((s) => s.name)).toEqual(["tdd", "push-fixes", "review-pr"]);
    expect(skills[1].usedBy).toEqual(["review-pr"]);
    expect(skills[0].userInvocable).toBe(false);
    expect(skills[0].files).toEqual(["skills/build/tdd/tests.md"]);
  });
});

describe("firstSentence", () => {
  test("keeps abbreviations inside the first sentence", () => {
    expect(firstSentence("Triage comments (e.g. from a PR link). Then fix them.")).toBe(
      "Triage comments (e.g. from a PR link).",
    );
  });

  test("returns text with no sentence end unchanged", () => {
    expect(firstSentence("Shared rules")).toBe("Shared rules");
  });
});
