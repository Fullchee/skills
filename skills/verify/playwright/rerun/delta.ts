// Compares this checkout with the run record.ts saved (<spec dir>/last-run.json) and says which scenes
// need reshooting: those whose files changed since, or that failed. Prints MODE=full when there's
// nothing to build on, else the changed files, a rerun/keep line per scene, and the PR files no scene
// lists. Also moves each scene's `lines` past the edits above it, in shots/scenes.json, and prints the
// moves to copy into the spec's SCENES. Safe to rerun: it always starts from the recorded lines.
// Usage (from the repo root): node delta.ts <spec dir> --base <BASE> [--before-after]
import { execFileSync } from "node:child_process";
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { basename, resolve } from "node:path";
import { parseArgs } from "node:util";

import { outcomes, resultsFile } from "../../playwright-harness/harness/results.ts";
import type { DiffLine, RecordedScene } from "../../playwright-harness/harness/support.ts";

import type { LastRun } from "./record.ts";

const { values, positionals } = parseArgs({
    allowPositionals: true,
    options: { base: { type: "string" }, "before-after": { type: "boolean" } },
});
const specDir = resolve(positionals[0] ?? ".");
const ticket = basename(specDir);
const git = (...args: string[]) => execFileSync("git", args, { encoding: "utf8" }).trim();
const list = (text: string) => text.split("\n").filter(Boolean);

const full = (reason: string): never => {
    console.log(`MODE=full\nREASON=${reason}`);
    process.exit(0);
};

const stateFile = `${specDir}/last-run.json`;
const index = `${specDir}/shots/scenes.json`;
if (!existsSync(stateFile)) full("no earlier run recorded for this checkout");
if (!existsSync(`${specDir}/${ticket}.spec.ts`) || !existsSync(index)) full("the earlier run's spec or scenes are gone");
const last = JSON.parse(readFileSync(stateFile, "utf8")) as LastRun;
try {
    git("cat-file", "-e", `${last.sha}^{commit}`);
} catch {
    full(`the recorded commit ${last.sha} is gone`);
}
const base = values.base ?? last.base;
if (base !== last.base) full(`the PR's base moved from ${last.base} to ${base}`);
if (values["before-after"] && !last.beforeAfter) full("before/after asked for, but the earlier run was plain");

const mergeBase = git("merge-base", base, "HEAD");
// Files the PR touches now or touched then: a merge from the base also changes other files, which
// aren't this PR's behaviour. -w and --ignore-blank-lines drop formatting-only edits.
const prFiles = new Set([...list(git("diff", "--name-only", mergeBase)), ...list(git("diff", "--name-only", last.mergeBase, last.sha))]);
const changed = list(git("diff", "-w", "--ignore-blank-lines", "--name-only", last.sha)).filter((f) => prFiles.has(f));

const file = resultsFile(specDir);
const failed = new Set(file ? outcomes(file).filter((o) => !o.passed).map((o) => o.title) : []);
const recorded = JSON.parse(readFileSync(index, "utf8")) as Record<string, RecordedScene>;

// Where line `n` of the old file sits after the edits in `git diff -U0 <from> [<to>] -- path`, or
// undefined when an edit rewrote it.
const hunks = new Map<string, number[][]>();
const shift = (path: string, n: number, ...revs: string[]) => {
    const key = `${revs.join("..")}:${path}`;
    if (!hunks.has(key)) {
        const diff = git("diff", "-U0", ...revs, "--", path);
        hunks.set(key, [...diff.matchAll(/^@@ -(\d+)(?:,(\d+))? \+\d+(?:,(\d+))? @@/gm)].map(([, a, b, d]) => [+a, +(b ?? 1), +(d ?? 1)]));
    }
    let moved = n;
    for (const [start, removed, added] of hunks.get(key)!) {
        if (removed === 0) moved += n > start ? added : 0;
        else if (n >= start + removed) moved += added - removed;
        else if (n >= start) return undefined;
    }
    return moved;
};

const rows: string[] = [];
const moves: string[] = [];
const covered = new Set<string>();
for (const scene of Object.values(recorded).sort((a, b) => a.key.localeCompare(b.key, undefined, { numeric: true }))) {
    const paths = new Set([...(scene.paths ?? []), ...(scene.lines ?? []).map((l) => l.path)]);
    paths.forEach((p) => covered.add(p));
    const hits = changed.filter((f) => paths.has(f));
    const reasons = [
        ...(hits.length ? [hits.join(", ")] : []),
        ...(!paths.size && changed.length ? ["lists no paths"] : []),
        ...(failed.has(scene.test) ? ["failed last run"] : []),
        ...(last.scenes[scene.key] ? [] : ["not in the last record"]),
    ];
    rows.push(`${reasons.length ? "rerun" : "keep "} ${scene.key}  ${scene.test}${reasons.length ? `  (${reasons.join("; ")})` : ""}`);

    const original = last.scenes[scene.key]?.lines;
    if (!original) continue;
    scene.lines = original.map((line): DiffLine => {
        const revs = line.side === "LEFT" ? [last.mergeBase, mergeBase] : [last.sha];
        const moved = shift(line.path, line.line, ...revs);
        if (moved === undefined) moves.push(`${scene.key} ${line.path}:${line.line} sits in an edited hunk: rerun the scene or pick a new line`);
        else if (moved !== line.line) moves.push(`${scene.key} ${line.path}:${line.line} → ${moved}${line.side === "LEFT" ? " (LEFT)" : ""}`);
        return { ...line, line: moved ?? line.line };
    });
}
writeFileSync(index, JSON.stringify(recorded, null, 2));

const dirty = git("status", "--porcelain", "--untracked-files=no") ? " (+uncommitted)" : "";
console.log(`MODE=${rows.some((r) => r.startsWith("rerun")) ? "partial" : "none"}`);
console.log(`BEFORE_AFTER=${last.beforeAfter ? "yes" : "no"}`);
console.log(`LAST=${last.sha} at ${last.at}  NOW=${git("rev-parse", "HEAD")}${dirty}`);
console.log(`DIFF=git diff -w ${last.sha} -- ${changed.join(" ") || "(nothing)"}`);
console.log(`\nCHANGED (PR files edited since the last run):\n${changed.map((f) => `  ${f}`).join("\n") || "  (none)"}`);
console.log(`\nSCENES:\n${rows.map((r) => `  ${r}`).join("\n")}`);
const unmapped = changed.filter((f) => !covered.has(f));
if (unmapped.length) console.log(`\nUNMAPPED (no scene lists it; new behaviour?):\n${unmapped.map((f) => `  ${f}`).join("\n")}`);
if (moves.length) console.log(`\nLINES (scenes.json updated; copy into the spec's SCENES):\n${moves.map((m) => `  ${m}`).join("\n")}`);
