// Saves what this run covered to <spec dir>/last-run.json, so the next run's delta.ts can reshoot only
// what changed since: the commit (uncommitted edits included, via `git stash create`, pinned under
// refs/playwright/<TICKET> so gc keeps it), the merge base, and per scene its lines and Jira comment.
// Also keeps a copy of the published section as last-section.md, which the next
// run can look back at. Run it last, after Publish (or after Look when Publish is skipped).
// Usage (from the repo root):
//   node record.ts <spec dir> --base <BASE> [--before-after] [--changed k1,k2] [--jira URL] [--section FILE]
//   --changed: the scenes this run reshot; the rest keep their earlier record. Omit after a full run.
import { execFileSync } from "node:child_process";
import { copyFileSync, existsSync, readFileSync, writeFileSync } from "node:fs";
import { basename, resolve } from "node:path";
import { parseArgs } from "node:util";

import type { DiffLine, RecordedScene } from "../../playwright-harness/harness/support.ts";

export interface LastRun {
    sha: string; // the tree the run tested
    base: string;
    mergeBase: string;
    beforeAfter: boolean;
    at: string;
    scenes: Record<string, { sha: string; lines?: DiffLine[]; jira?: string }>;
}

const { values, positionals } = parseArgs({
    allowPositionals: true,
    options: {
        base: { type: "string" },
        "before-after": { type: "boolean" },
        changed: { type: "string" },
        jira: { type: "string" },
        section: { type: "string" },
    },
});
if (!values.base) throw new Error("--base is required (setup.sh prints it)");
const specDir = resolve(positionals[0] ?? ".");
const ticket = basename(specDir);
const git = (...args: string[]) => execFileSync("git", args, { encoding: "utf8" }).trim();

const sha = git("stash", "create") || git("rev-parse", "HEAD");
git("update-ref", `refs/playwright/${ticket}`, sha);

const stateFile = `${specDir}/last-run.json`;
const previous = existsSync(stateFile) ? (JSON.parse(readFileSync(stateFile, "utf8")) as LastRun) : undefined;
// No scenes.json when every scenario was ⏭️: record the run with no scenes.
const index = `${specDir}/shots/scenes.json`;
const recorded = existsSync(index) ? (JSON.parse(readFileSync(index, "utf8")) as Record<string, RecordedScene>) : {};
const changed = values.changed ? new Set(values.changed.split(",")) : undefined;

const scenes: LastRun["scenes"] = {};
for (const scene of Object.values(recorded)) {
    const kept = changed && !changed.has(scene.key) ? previous?.scenes[scene.key] : undefined;
    scenes[scene.key] = kept
        ? { ...kept, lines: scene.lines }
        : { sha, lines: scene.lines, jira: values.jira };
}

const state: LastRun = {
    sha,
    base: values.base,
    mergeBase: git("merge-base", values.base, "HEAD"),
    beforeAfter: Boolean(values["before-after"]),
    at: new Date().toISOString(),
    scenes,
};
writeFileSync(stateFile, JSON.stringify(state, null, 2));
if (values.section) copyFileSync(values.section, `${specDir}/last-section.md`);
console.log(`recorded ${Object.keys(scenes).length} scene(s) at ${sha} in ${stateFile}`);
