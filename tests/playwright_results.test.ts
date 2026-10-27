import assert from "node:assert/strict";
import { mkdirSync, readFileSync, utimesSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { describe, test } from "node:test";

import { imageOf, mark, merge, outcomes, resultsFile, scenes } from "../skills/verify/playwright-harness/harness/results.ts";
import { report, repo, scene, writeScenes } from "./playwright_helpers.ts";

const writeJson = (path: string, data: unknown) => writeFileSync(path, JSON.stringify(data));

describe("resultsFile", () => {
    test("none, one, or the newest of the two", () => {
        const { specDir } = repo();
        assert.equal(resultsFile(specDir), undefined);
        writeJson(`${specDir}/results.json`, report([]));
        assert.equal(resultsFile(specDir), `${specDir}/results.json`);
        writeJson(`${specDir}/results-after.json`, report([]));
        utimesSync(`${specDir}/results.json`, new Date(1000), new Date(1000));
        assert.equal(resultsFile(specDir), `${specDir}/results-after.json`);
    });
});

describe("outcomes", () => {
    test("passes, failures with ANSI stripped, and a failure with no message", () => {
        const { specDir } = repo();
        const message = `\x1b[31mTHEN: boom\x1b[39m\n${Array.from({ length: 12 }, (_, i) => `detail ${i}`).join("\n")}`;
        const data = report([["ok", true], ["bad", false, message], ["silent", false]]);
        // Nested suites are walked too.
        data.suites.push({ specs: [], suites: [{ specs: report([["nested", true]]).suites[0].specs }] } as never);
        writeJson(`${specDir}/results.json`, data);
        const [ok, bad, silent, nested] = outcomes(`${specDir}/results.json`);
        assert.deepEqual(ok, { title: "ok", passed: true });
        assert.equal(bad.error, "THEN: boom");
        assert.equal(bad.detail?.split("\n").length, 11);
        assert.match(bad.detail!, /at DEV-1\.spec\.ts:7$/);
        assert.deepEqual(silent, { title: "silent", passed: false });
        assert.deepEqual(nested, { title: "nested", passed: true });
    });
});

describe("scenes", () => {
    test("empty without scenes.json; else only tests that ran, sorted numerically", () => {
        const { specDir } = repo();
        assert.deepEqual(scenes(specDir, []), []);
        writeScenes(specDir, [scene("10-x"), scene("2-y"), scene("3-gone")]);
        const ran = [{ title: "test 10-x", passed: true }, { title: "test 2-y", passed: true }];
        assert.deepEqual(scenes(specDir, ran).map((s) => s.key), ["2-y", "10-x"]);
    });
});

describe("imageOf", () => {
    test("plain shot, side-by-side when any exists, undefined when missing", () => {
        const { specDir } = repo();
        assert.equal(imageOf(specDir, "1-a"), undefined);
        mkdirSync(`${specDir}/shots/plain`, { recursive: true });
        writeFileSync(`${specDir}/shots/plain/1-a.png`, "");
        assert.equal(imageOf(specDir, "1-a"), `${specDir}/shots/plain/1-a.png`);
        mkdirSync(`${specDir}/side-by-side`);
        writeFileSync(`${specDir}/side-by-side/1-a.png`, "");
        assert.equal(imageOf(specDir, "1-a"), `${specDir}/side-by-side/1-a.png`);
    });
});

test("mark", () => {
    assert.equal(mark({ title: "t", passed: true }), "✅");
    assert.equal(mark({ title: "t", passed: false }), "❌");
    assert.equal(mark(undefined), "❌");
});

describe("merge", () => {
    test("keeps every listed test, the newest result winning, in list order", () => {
        const { specDir } = repo();
        const [prev, next, list] = ["prev", "next", "list"].map((n) => join(specDir, `${n}.json`));
        writeJson(prev, report([["a", false, "old"], ["b", true]]));
        writeJson(next, report([["a", true]]));
        writeJson(list, report([["b", true], ["a", true], ["new", true]]));
        merge(prev, next, list);
        const specs = JSON.parse(readFileSync(next, "utf8")).suites[0].specs;
        assert.deepEqual(specs.map((s: { title: string; ok: boolean }) => [s.title, s.ok]), [["b", true], ["a", true]]);
    });
});

describe("CLI", () => {
    test("prints one line per test and a total", () => {
        const r = repo();
        writeJson(`${r.specDir}/results.json`, report([["ok", true], ["bad", false, "THEN: boom"]]));
        const run = r.node("playwright-harness/harness/results.ts", r.specDir);
        assert.equal(run.status, 0);
        assert.match(run.stdout, /^✅ ok\n❌ bad\n {5}THEN: boom\n {5}at DEV-1\.spec\.ts:7\n1 passed, 1 failed\n$/);
    });

    test("fails without a results file", () => {
        const r = repo();
        const run = r.node("playwright-harness/harness/results.ts", r.specDir);
        assert.notEqual(run.status, 0);
        assert.match(run.stderr, /no results\.json under/);
    });

    test("--merge rewrites the next report", () => {
        const r = repo();
        const [prev, next, list] = ["prev", "next", "list"].map((n) => join(r.specDir, `${n}.json`));
        writeJson(prev, report([["a", true]]));
        writeJson(next, report([]));
        writeJson(list, report([["a", true]]));
        assert.equal(r.node("playwright-harness/harness/results.ts", "--merge", prev, next, list).status, 0);
        assert.equal(JSON.parse(readFileSync(next, "utf8")).suites[0].specs[0].title, "a");
    });

    test("reads a results.json path directly", () => {
        const r = repo();
        writeJson(`${r.specDir}/x.json`, report([["ok", true]]));
        assert.equal(r.node("playwright-harness/harness/results.ts", `${r.specDir}/x.json`).stdout, "✅ ok\n1 passed, 0 failed\n");
    });
});
