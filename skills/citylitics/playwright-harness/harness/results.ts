// Reads the JSON reports run.sh writes (<spec dir>/results[-<phase>].json) and the scenes shoot()
// recorded, so the Publish scripts know each scenario's ✅/❌ without re-reading the run log.
// Usage (prints a one-line-per-test summary): node results.ts <spec dir | results.json>
//        (run.sh, after a -g run):            node results.ts --merge <prev.json> <results.json> <list.json>
import { existsSync, readdirSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { basename } from "node:path";

import type { RecordedScene } from "./support.ts";

export interface Outcome {
    title: string;
    passed: boolean;
    error?: string; // first line of the first error, ANSI escapes stripped
    detail?: string; // its first DETAIL_LINES lines and spec location, for run.sh's failure output
}

interface Spec {
    title: string;
    ok: boolean;
    tests: { results: { error?: { message?: string; location?: { file: string; line: number } } }[] }[];
}

interface Suite {
    specs?: Spec[];
    suites?: Suite[];
}

const DETAIL_LINES = 10;

const stripAnsi = (text: string) => text.replace(/\x1b\[[0-9;]*[A-Za-z]/g, "");

function* specsOf(suites: Suite[] = []): Generator<Spec> {
    for (const suite of suites) {
        yield* suite.specs ?? [];
        yield* specsOf(suite.suites);
    }
}

// The newest of results.json and results-after.json: a plain run, or the after phase of before-after.sh.
export function resultsFile(specDir: string): string | undefined {
    return [`${specDir}/results.json`, `${specDir}/results-after.json`]
        .filter((file) => existsSync(file))
        .sort((a, b) => statSync(b).mtimeMs - statSync(a).mtimeMs)[0];
}

export function outcomes(file: string): Outcome[] {
    const report = JSON.parse(readFileSync(file, "utf8")) as { suites: Suite[] };
    return [...specsOf(report.suites)].map((spec) => {
        const error = spec.tests.flatMap((t) => t.results).find((r) => r.error?.message)?.error;
        if (spec.ok || !error?.message) return { title: spec.title, passed: spec.ok };
        const lines = stripAnsi(error.message).trim().split("\n");
        const at = error.location ? `at ${basename(error.location.file)}:${error.location.line}` : "";
        return {
            title: spec.title,
            passed: false,
            error: lines[0],
            detail: [...lines.slice(0, DETAIL_LINES), at].filter(Boolean).join("\n"),
        };
    });
}

// Scenes from this run, numerically by key; scenes left over from renamed or deleted tests are dropped.
export function scenes(specDir: string, ran: Outcome[]): RecordedScene[] {
    const index = `${specDir}/shots/scenes.json`;
    if (!existsSync(index)) return [];
    const titles = new Set(ran.map((o) => o.title));
    return Object.values(JSON.parse(readFileSync(index, "utf8")) as Record<string, RecordedScene>)
        .filter((scene) => titles.has(scene.test))
        .sort((a, b) => a.key.localeCompare(b.key, undefined, { numeric: true }));
}

// The scene's image as collect.sh picks it (the side-by-side when before-after.sh made any, else the
// plain shot), or undefined for an evidence() scene, which has none.
export function imageOf(specDir: string, key: string): string | undefined {
    const composed = `${specDir}/side-by-side`;
    const pngs = existsSync(composed) && readdirSync(composed).some((f) => f.endsWith(".png"));
    const png = `${pngs ? composed : `${specDir}/shots/plain`}/${key}.png`;
    return existsSync(png) ? png : undefined;
}

export const mark = (outcome?: Outcome) => (outcome?.passed ? "✅" : "❌");

// After a run filtered with -g, rewrites NEXT to hold every test the spec still has (LIST, from
// `--list --reporter=json`): its own result when it just ran, else PREV's. A flat report, which is all
// outcomes() reads, in the spec's test order.
export function merge(prev: string, next: string, list: string): void {
    const read = (file: string) => [...specsOf((JSON.parse(readFileSync(file, "utf8")) as { suites: Suite[] }).suites)];
    const latest = new Map([...read(prev), ...read(next)].map((spec) => [spec.title, spec]));
    const specs = read(list).flatMap((spec) => latest.get(spec.title) ?? []);
    writeFileSync(next, JSON.stringify({ suites: [{ specs }] }, null, 2));
}

if (import.meta.main && process.argv[2] === "--merge") {
    const [prev, next, list] = process.argv.slice(3);
    merge(prev, next, list);
} else if (import.meta.main) {
    const target = process.argv[2] ?? ".";
    const file = target.endsWith(".json") ? target : resultsFile(target);
    if (!file) throw new Error(`no results.json under ${target}: run the specs with run.sh first`);
    const ran = outcomes(file);
    for (const o of ran) console.log(`${mark(o)} ${o.title}${o.detail ? `\n${o.detail.replace(/^/gm, "     ")}` : ""}`);
    const failed = ran.filter((o) => !o.passed).length;
    console.log(`${ran.length - failed} passed, ${failed} failed`);
}
