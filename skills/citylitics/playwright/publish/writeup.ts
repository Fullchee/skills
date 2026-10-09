// Renders the per-scenario part of the Publish write-up from the run's results and scenes, so only the
// summary line and the "Who calls what" table are left to write by hand. Images are referenced as
// ./<TICKET>-<key>.png, the names collect.sh gives them, which `gh pr edit --attach` rewrites on upload.
// Usage (from the repo root):
//   node writeup.ts <spec dir> [--video] [--attachment-id N [--zip-link URL]]   scenario sections (+ run-it-yourself)
//     [--changed k1,k2]   a re-run's Jira comment: scenes not in the list get one line linking the
//                         comment that last showed them (from last-run.json) instead of their image
//   node writeup.ts <spec dir> --prompt --attachment-id N                         the reviewer prompt alone
// The ticket is the spec dir's name. ⏭️ scenarios have no test, so add them by hand.
import { execFileSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import { basename, dirname, resolve } from "node:path";
import { parseArgs } from "node:util";

import { mark, outcomes, resultsFile, scenes } from "../harness/results.ts";
import type { LastRun } from "../rerun/record.ts";

const { values, positionals } = parseArgs({
    allowPositionals: true,
    options: {
        video: { type: "boolean" },
        prompt: { type: "boolean" },
        "attachment-id": { type: "string" },
        "zip-link": { type: "string" },
        changed: { type: "string" },
    },
});
const specDir = resolve(positionals[0] ?? ".");
const ticket = basename(specDir);
const here = dirname(new URL(import.meta.url).pathname);
const branch = execFileSync("git", ["rev-parse", "--abbrev-ref", "HEAD"], { encoding: "utf8" }).trim();

const fill = (template: string, vars: Record<string, string>) =>
    template.replace(/\{\{(\w+)\}\}/g, (_, name: string) => vars[name] ?? `{{${name}}}`);

const prompt = () =>
    fill(readFileSync(`${here}/templates/reviewer-prompt.txt`, "utf8").trimEnd(), {
        TICKET: ticket,
        BRANCH: branch,
        ATTACHMENT_ID: values["attachment-id"] ?? "",
    });

if (values.prompt) {
    if (!values["attachment-id"]) throw new Error("--prompt needs --attachment-id (the zip's Jira attachment id)");
    console.log(prompt());
    process.exit(0);
}

const file = resultsFile(specDir);
if (!file) throw new Error(`no results.json under ${specDir}: run the specs with run.sh first`);
const ran = outcomes(file);
const recorded = scenes(specDir, ran);
const sections: string[] = [];
const changed = values.changed ? new Set(values.changed.split(",")) : undefined;
const stateFile = `${specDir}/last-run.json`;
const last = changed && existsSync(stateFile) ? (JSON.parse(readFileSync(stateFile, "utf8")) as LastRun) : undefined;

for (const scene of recorded) {
    const outcome = ran.find((o) => o.title === scene.test);
    if (changed && !changed.has(scene.key)) {
        const earlier = last?.scenes[scene.key];
        const where = earlier?.jira ? `; screenshot in [the earlier comment](${earlier.jira})` : "";
        sections.push(`#### ${mark(outcome)} ${scene.title}\n\n_Unchanged since ${earlier?.sha.slice(0, 7) ?? "the last run"}${where}._\n`);
        continue;
    }
    const lines = [`#### ${mark(outcome)} ${scene.title}`, ""];
    lines.push(...scene.steps.map((step, i) => `${i + 1}. ${step}`), "");
    if (scene.api) lines.push(`**API:** ${scene.api.who} → \`${scene.api.call}\`, from ${scene.api.from}`, "");
    lines.push(`![${scene.title}](./${ticket}-${scene.key}.png)`, "");
    if (values.video && scene.video) lines.push(`![${scene.title} (video)](./${ticket}-${scene.key}.webm)`, "");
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
            ZIP_LINK: values["zip-link"] ?? `./${ticket}-playwright.zip`,
            PROMPT: prompt(),
        })
    );
}

console.log(sections.join("\n"));
