// Renders the Publish write-up: the summary, "Who calls what" table, and ⏭️ scenarios from
// <spec dir>/scope.json (the model writes it), a before/after table of the evidence() scenes (no
// screenshot), then a section per scene from the run's results, then run-it-yourself. Images are referenced as ./<TICKET>-<key>.png, the names collect.sh gives them;
// publish.sh swaps them for Jira attachments or GitHub uploads.
// Usage (from the repo root):
//   node writeup.ts <spec dir> [--attachment-id N]   N: the Jira zip's id; adds the run-it-yourself section
//     [--changed k1,k2]   a re-run's Jira comment: scenes not in the list get one line linking the
//                         comment that last showed them (from last-run.json) instead of their image
//     [--html]            the PR version: response diffs fold into <details> (Jira's converter drops raw HTML)
// A scene with shots/before/<key>.json and shots/after/<key>.json (saveResponse, evidence) gets a diff;
// an evidence() scene on a plain run shows shots/plain/<key>.json instead.
// The ticket is the spec dir's name. Warns on stderr about table rows naming a scene this run didn't record.
import { execFileSync, spawnSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import { basename, dirname, resolve } from "node:path";
import { parseArgs } from "node:util";

import { imageOf, mark, outcomes, resultsFile, scenes } from "../../playwright-harness/harness/results.ts";
import type { RecordedScene } from "../../playwright-harness/harness/support.ts";
import type { LastRun } from "../rerun/record.ts";

const { values, positionals } = parseArgs({
    allowPositionals: true,
    options: {
        "attachment-id": { type: "string" },
        changed: { type: "string" },
        html: { type: "boolean" },
    },
});
const specDir = resolve(positionals[0] ?? ".");
const ticket = basename(specDir);
const JIRA_SITE = "https://citylitics.atlassian.net";
const here = dirname(new URL(import.meta.url).pathname);
const branch = execFileSync("git", ["rev-parse", "--abbrev-ref", "HEAD"], { encoding: "utf8" }).trim();

// What only the model knows, written at steps 3-4: kept in the spec dir so a re-run edits it.
interface Scope {
    summary: string; // one line: what was compared (the endpoint or page) and the PR number
    callers: Caller[]; // one per consumer of the changed surface
    skipped: { title: string; reason: string }[]; // scenarios with no test, and what the diff lacks
}

interface Caller {
    scene: string; // the scene key whose screenshot shows this caller
    diff: string; // what this PR changes for the caller, in one sentence
    caller: string; // who or what makes the call (bot, React modal, staff user)
    call: string; // method and path, or the form POST
    auth?: string; // token, session, or permission; the column shows only when some row sets it
}

const scopeFile = `${specDir}/scope.json`;
if (!existsSync(scopeFile)) throw new Error(`${scopeFile} missing: write it before publishing (SKILL.md step 4)`);
const scope = JSON.parse(readFileSync(scopeFile, "utf8")) as Scope;

const fill = (template: string, vars: Record<string, string>) =>
    template.replace(/\{\{(\w+)\}\}/g, (_, name: string) => vars[name] ?? `{{${name}}}`);

const prompt = () =>
    fill(readFileSync(`${here}/templates/reviewer-prompt.txt`, "utf8").trimEnd(), {
        TICKET: ticket,
        BRANCH: branch,
        ATTACHMENT_ID: values["attachment-id"] ?? "",
    });

const file = resultsFile(specDir);
if (!file) throw new Error(`no results.json under ${specDir}: run the specs with run.sh first`);
const ran = outcomes(file);
const recorded = scenes(specDir, ran);
const changed = values.changed ? new Set(values.changed.split(",")) : undefined;
const stateFile = `${specDir}/last-run.json`;
const last = changed && existsSync(stateFile) ? (JSON.parse(readFileSync(stateFile, "utf8")) as LastRun) : undefined;
const image = (key: string, alt = "") => (imageOf(specDir, key) ? `![${alt}](./${ticket}-${key}.png)` : undefined);
const kept = (key: string) => changed !== undefined && !changed.has(key);

// The before/after diff of the scene's saved response or evidence() data, or undefined when either
// phase saved none (an evidence() scene on a plain run shows its data instead). Capped so it can't
// dwarf the screenshot or push the Jira comment past its size limit.
const MAX_DIFF_LINES = 80;
const capped = (lines: string[]) => {
    const shown = lines.slice(0, MAX_DIFF_LINES);
    if (lines.length > shown.length) shown.push(`… ${lines.length - shown.length} more lines`);
    return shown;
};
const fold = (label: string, block: string[]) =>
    values.html
        ? [`<details><summary>${label}</summary>`, "", ...block, "", "</details>", ""]
        : [`**${label}:**`, "", ...block, ""];
const savedDiff = (scene: RecordedScene): string[] | undefined => {
    const what = scene.evidence ? "Data" : "Response";
    const [before, after, plain] = ["before", "after", "plain"].map((phase) => `${specDir}/shots/${phase}/${scene.key}.json`);
    if (!existsSync(before) || !existsSync(after)) {
        if (!scene.evidence || !existsSync(plain)) return undefined;
        return fold(what, ["```json", ...capped(readFileSync(plain, "utf8").trimEnd().split("\n")), "```"]);
    }
    const diff = spawnSync("git", ["diff", "--no-index", "--no-color", "-U3", before, after], { encoding: "utf8" });
    if (diff.status === 0) {
        const { status } = JSON.parse(readFileSync(after, "utf8")) as { status?: number };
        return [`_${what} unchanged${status === undefined ? "" : ` (status ${status})`}._`, ""];
    }
    if (diff.status !== 1) throw new Error(`git diff of ${scene.key}.json failed: ${diff.stderr}`);
    const all = diff.stdout.trimEnd().split("\n");
    const hunks = all.slice(all.findIndex((line) => line.startsWith("@@")));
    return fold(`${what} diff`, ["```diff", ...capped(hunks), "```"]);
};

// "∣", not "\|": Jira's wiki tables have no escape for a pipe, even in code.
const cell = (text: string) => text.replace(/\|/g, "∣").replace(/\n/g, " ");
const keys = new Set(recorded.map((scene) => scene.key));
const withAuth = scope.callers.some((c) => c.auth);
const header = ["Screenshot", "Diff", "Caller", "Call", ...(withAuth ? ["Auth"] : [])];
const rows = scope.callers.map((c) => {
    if (!keys.has(c.scene)) console.error(`scope.json: caller "${c.caller}" names scene "${c.scene}", which this run didn't record`);
    const earlier = last?.scenes[c.scene]?.jira;
    const shot = !keys.has(c.scene) ? "(none)"
        : !kept(c.scene) ? image(c.scene) ?? "data, below"
        : earlier ? `[earlier](${earlier})` : "unchanged";
    return [shot, c.diff, c.caller, c.call, ...(withAuth ? [c.auth ?? ""] : [])];
});

const sections: string[] = [`${scope.summary}\n`];
if (rows.length) {
    sections.push(
        ["**Who calls what, from where**", "", `| ${header.join(" | ")} |`, `|${header.map(() => "---|").join("")}`,
            ...rows.map((row) => `| ${row.map(cell).join(" | ")} |`), ""].join("\n")
    );
}
// Evidence scenes have no image to compare, so their before/after captions sit in one table.
const evidenceScenes = recorded.filter((scene) => scene.evidence);
if (evidenceScenes.length) {
    const head = ["Scenario", "Before (base)", "After (this PR)", "Evidence"];
    sections.push(
        ["**Before / after (no screenshot: nothing in the browser shows it)**", "", `| ${head.join(" | ")} |`, `|${head.map(() => "---|").join("")}`,
            ...evidenceScenes.map((scene) => {
                const outcome = ran.find((o) => o.title === scene.test);
                return `| ${[`${mark(outcome)} ${scene.title}`, scene.before, scene.after, scene.evidence!].map(cell).join(" | ")} |`;
            }), ""].join("\n")
    );
}
for (const { title, reason } of scope.skipped) sections.push(`#### ⏭️ ${title}\n\nNot tested: ${reason}\n`);

for (const scene of recorded) {
    const outcome = ran.find((o) => o.title === scene.test);
    if (kept(scene.key)) {
        const earlier = last?.scenes[scene.key];
        const where = earlier?.jira ? `; screenshot in [the earlier comment](${earlier.jira})` : "";
        sections.push(`#### ${mark(outcome)} ${scene.title}\n\n_Unchanged since ${earlier?.sha.slice(0, 7) ?? "the last run"}${where}._\n`);
        continue;
    }
    const lines = [`#### ${mark(outcome)} ${scene.title}`, ""];
    lines.push(...scene.steps.map((step, i) => `${i + 1}. ${step}`), "");
    if (scene.api) lines.push(`**API:** ${scene.api.who} → \`${scene.api.call}\`, from ${scene.api.from}`, "");
    const shot = image(scene.key, scene.title);
    if (shot) lines.push(shot, "");
    else lines.push(`**Evidence:** ${scene.evidence} (captions in the before/after table)`, "");
    lines.push(...(savedDiff(scene) ?? []));
    if (outcome?.error) lines.push("```", outcome.error, "```", "");
    sections.push(lines.join("\n"));
}

// A test that failed before shoot() recorded its scene still gets a heading and its error.
const shot = new Set(recorded.map((scene) => scene.test));
for (const outcome of ran.filter((o) => !shot.has(o.title))) {
    const detail = outcome.error ? `\`\`\`\n${outcome.error}\n\`\`\`` : "_No screenshot: the test never reached `shoot()`._";
    sections.push(`#### ${mark(outcome)} ${outcome.title}\n\n${detail}\n`);
}

if (values["attachment-id"]) {
    sections.push(
        fill(readFileSync(`${here}/templates/run-yourself.md`, "utf8"), {
            TICKET: ticket,
            BRANCH: branch,
            ZIP_LINK: `${JIRA_SITE}/rest/api/2/attachment/content/${values["attachment-id"]}`,
            PROMPT: prompt(),
        })
    );
}

console.log(sections.join("\n"));
