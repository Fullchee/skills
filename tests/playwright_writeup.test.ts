import assert from "node:assert/strict";
import { mkdirSync, writeFileSync } from "node:fs";
import { describe, test } from "node:test";

import { TICKET, report, repo, scene, writeScenes } from "./playwright_helpers.ts";

const WRITEUP = "playwright/publish/writeup.ts";

const SCOPE = {
    summary: "Compared GET /api/x on PR #7.",
    callers: [
        { scene: "1-ui", diff: "Adds a | column", caller: "React modal", call: "`GET /api/x`", auth: "session" },
        { scene: "9-missing", diff: "Nothing shot", caller: "bot", call: "`GET /api/y`" },
    ],
    skipped: [{ title: "Scenario 5: toast", reason: "no toast renderer" }],
};

function specDir({ scope = SCOPE as object | null, results = true } = {}) {
    const r = repo();
    r.write("README", "x");
    r.commit("init");
    const dir = r.specDir;
    if (scope) writeFileSync(`${dir}/scope.json`, JSON.stringify(scope));
    writeScenes(dir, [
        scene("1-ui", { api: { who: "user (u@x)", call: "GET /api/x", from: "the modal" } }),
        scene("2-evidence", { evidence: "SELECT count(*)" }),
        scene("3-diff"),
        scene("4-same"),
        scene("5-bare-evidence", { evidence: "SELECT 1" }),
    ]);
    for (const phase of ["plain", "before", "after"]) mkdirSync(`${dir}/shots/${phase}`, { recursive: true });
    writeFileSync(`${dir}/shots/plain/1-ui.png`, "");
    writeFileSync(`${dir}/shots/plain/2-evidence.json`, '{\n  "count": 3\n}\n');
    writeFileSync(`${dir}/shots/before/3-diff.json`, '{\n  "a": 1\n}\n');
    writeFileSync(`${dir}/shots/after/3-diff.json`, '{\n  "a": 2\n}\n');
    writeFileSync(`${dir}/shots/before/4-same.json`, '{ "status": 200 }\n');
    writeFileSync(`${dir}/shots/after/4-same.json`, '{ "status": 200 }\n');
    if (results) {
        const ran: [string, boolean, string?][] = [
            ["test 1-ui", true], ["test 2-evidence", false, "THEN: count is 4"], ["test 3-diff", true],
            ["test 4-same", true], ["test 5-bare-evidence", true], ["never shot", false, "timeout"], ["no error", false],
        ];
        writeFileSync(`${dir}/results.json`, JSON.stringify(report(ran)));
    }
    return r;
}

describe("writeup.ts errors", () => {
    test("missing scope.json", () => {
        const r = specDir({ scope: null });
        const run = r.node(WRITEUP, r.specDir);
        assert.notEqual(run.status, 0);
        assert.match(run.stderr, /scope\.json missing/);
    });

    test("missing results", () => {
        const r = specDir({ results: false });
        const run = r.node(WRITEUP, r.specDir);
        assert.notEqual(run.status, 0);
        assert.match(run.stderr, /no results\.json under/);
    });
});

describe("writeup.ts", () => {
    test("plain write-up: table, evidence table, skipped, one section per scene", () => {
        const r = specDir();
        const run = r.node(WRITEUP, r.specDir);
        assert.equal(run.status, 0, run.stderr);
        const out = run.stdout;
        assert.match(run.stderr, /caller "bot" names scene "9-missing", which this run didn't record/);
        assert.ok(out.startsWith(`${SCOPE.summary}\n`));
        assert.match(out, /\| Screenshot \| Diff \| Caller \| Call \| Auth \|\n\|---\|---\|---\|---\|---\|\n/);
        assert.ok(out.includes(`| ![](./${TICKET}-1-ui.png) | Adds a ∣ column | React modal | \`GET /api/x\` | session |`));
        assert.ok(out.includes("| (none) | Nothing shot | bot | `GET /api/y` |  |"));
        assert.ok(out.includes("| ❌ Scene 2-evidence | old | new | SELECT count(*) |"));
        assert.ok(out.includes("#### ⏭️ Scenario 5: toast\n\nNot tested: no toast renderer\n"));
        assert.ok(out.includes("#### ✅ Scene 1-ui\n\n1. Go to /\n\n**API:** user (u@x) → `GET /api/x`, from the modal\n\n![Scene 1-ui](./DEV-1-1-ui.png)"));
        assert.ok(out.includes("**Evidence:** SELECT count(*) (captions in the before/after table)\n\n**Data:**\n\n```json\n{\n  \"count\": 3\n}\n```"));
        assert.ok(out.includes("```\nTHEN: count is 4\n```"));
        assert.ok(out.includes("**Response diff:**\n\n```diff\n@@ -1,3 +1,3 @@\n {\n-  \"a\": 1\n+  \"a\": 2\n }\n```"));
        assert.ok(out.includes("_Response unchanged (status 200)._"));
        assert.match(out, /#### ✅ Scene 5-bare-evidence\n\n1\. Go to \/\n\n\*\*Evidence:\*\* SELECT 1 \(captions in the before\/after table\)\n\n#### /);
        assert.ok(out.includes("#### ❌ never shot\n\n```\ntimeout\n```"));
        assert.ok(out.includes("#### ❌ no error\n\n_No screenshot: the test never reached `shoot()`._"));
        assert.doesNotMatch(out, /Run the scenarios yourself|<details>/);
    });

    test("--html folds diffs; --attachment-id adds run-it-yourself", () => {
        const r = specDir();
        const out = r.node(WRITEUP, r.specDir, "--html", "--attachment-id", "42").stdout;
        assert.ok(out.includes("<details><summary>Response diff</summary>\n\n```diff"));
        assert.ok(out.includes("### Run the scenarios yourself"));
        assert.ok(out.includes("https://citylitics.atlassian.net/rest/api/2/attachment/content/42"));
        assert.ok(out.includes("on this PR's branch (`main`)"));
        assert.doesNotMatch(out, /\{\{\w+\}\}/);
    });

    test("--changed links kept scenes to the comment that last showed them", () => {
        const r = specDir();
        const last = { scenes: { "1-ui": { sha: "abcdef1234", jira: "https://jira/c/1" }, "3-diff": { sha: "1234567890" } } };
        writeFileSync(`${r.specDir}/last-run.json`, JSON.stringify(last));
        const out = r.node(WRITEUP, r.specDir, "--changed", "2-evidence").stdout;
        assert.ok(out.includes("| [earlier](https://jira/c/1) | Adds a ∣ column |"));
        assert.ok(out.includes("#### ✅ Scene 1-ui\n\n_Unchanged since abcdef1; screenshot in [the earlier comment](https://jira/c/1)._"));
        assert.ok(out.includes("#### ✅ Scene 3-diff\n\n_Unchanged since 1234567._"));
        assert.ok(out.includes("#### ✅ Scene 4-same\n\n_Unchanged since the last run._"));
        assert.ok(out.includes("**Data:**"));
    });

    test("kept scene with no earlier comment shows unchanged; no callers or skips, no extra sections", () => {
        const r = specDir({ scope: { summary: "S", callers: [{ scene: "1-ui", diff: "d", caller: "c", call: "x" }], skipped: [] } });
        const out = r.node(WRITEUP, r.specDir, "--changed", "3-diff").stdout;
        assert.ok(out.includes("| Screenshot | Diff | Caller | Call |\n|---|---|---|---|\n| unchanged | d | c | x |"));
        const empty = specDir({ scope: { summary: "S", callers: [], skipped: [] } });
        assert.doesNotMatch(empty.node(WRITEUP, empty.specDir).stdout, /Who calls what/);
    });

    test("long diffs are capped at 80 lines", () => {
        const r = specDir();
        const big = (v: number) => JSON.stringify(Object.fromEntries(Array.from({ length: 100 }, (_, i) => [`k${i}`, v])), null, 2);
        writeFileSync(`${r.specDir}/shots/before/3-diff.json`, big(1));
        writeFileSync(`${r.specDir}/shots/after/3-diff.json`, big(2));
        const out = r.node(WRITEUP, r.specDir).stdout;
        assert.match(out, /… \d+ more lines\n```/);
    });
});
