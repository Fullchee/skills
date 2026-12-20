import { describe, expect, test } from "bun:test";
import { matchesQuery, snippet } from "./search";

const skill = { name: "review-pr", text: "Review a PR in parallel passes: bugs, rules and Merge risk" };

describe("matchesQuery", () => {
  test("needs every word, in any order and case", () => {
    expect(matchesQuery(skill, "Merge BUGS")).toBe(true);
    expect(matchesQuery(skill, "merge deploy")).toBe(false);
  });

  test("matches the name and treats a blank query as a match", () => {
    expect(matchesQuery(skill, "review-pr")).toBe(true);
    expect(matchesQuery(skill, "  ")).toBe(true);
  });
});

describe("snippet", () => {
  test("shows text around a body match", () => {
    expect(snippet(skill, "merge", 6)).toBe("…s and Merge risk");
  });

  test("shows nothing when the name already matches", () => {
    expect(snippet(skill, "review")).toBeNull();
  });
});
