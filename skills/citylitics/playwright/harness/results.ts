// Reads the JSON reports run.sh writes (<spec dir>/results[-<phase>].json) and the scenes shoot()
// recorded, so the Publish scripts know each scenario's ✅/❌ without re-reading the run log.
// Usage (prints a one-line-per-test summary): node results.ts <spec dir | results.json>
import { existsSync, readFileSync, statSync } from "node:fs";

import type { RecordedScene } from "./support.ts";

export interface Outcome {
    title: string;
    passed: boolean;
    error?: string; // first line of the first error, ANSI escapes stripped
}

interface Spec {
    title: string;
    ok: boolean;
    tests: { results: { error?: { message?: string } }[] }[];
}

interface Suite {
    specs?: Spec[];
    suites?: Suite[];
}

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
        const message = spec.tests.flatMap((t) => t.results).find((r) => r.error?.message)?.error?.message;
        return {
            title: spec.title,
            passed: spec.ok,
            error: spec.ok || !message ? undefined : stripAnsi(message).trim().split("\n")[0],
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

export const mark = (outcome?: Outcome) => (outcome?.passed ? "✅" : "❌");

if (import.meta.main) {
    const target = process.argv[2] ?? ".";
    const file = target.endsWith(".json") ? target : resultsFile(target);
    if (!file) throw new Error(`no results.json under ${target}: run the specs with run.sh first`);
    const ran = outcomes(file);
    for (const o of ran) console.log(`${mark(o)} ${o.title}${o.error ? `\n     ${o.error}` : ""}`);
    const failed = ran.filter((o) => !o.passed).length;
    console.log(`${ran.length - failed} passed, ${failed} failed`);
}
