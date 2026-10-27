import assert from "node:assert/strict";
import { existsSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { describe, test } from "node:test";

import { TICKET, lines, report, repo, scene, writeScenes } from "./playwright_helpers.ts";

const RECORD = "playwright/rerun/record.ts";
const DELTA = "playwright/rerun/delta.ts";

// main has a, b and other; the feature branch edits a and b and adds c, then records a run.
function recordedRun() {
    const r = repo();
    r.write("app/a.txt", lines(20));
    r.write("app/b.txt", lines(20));
    r.write("app/other.txt", lines(5));
    r.commit("base");
    r.git("checkout", "-q", "-b", "feature");
    r.write("app/a.txt", lines(20).replace("line 15\n", "line 15 changed\n"));
    r.write("app/b.txt", lines(20).replace("line 5\n", "line 5 changed\n"));
    r.write("app/c.txt", lines(3));
    r.commit("feature");
    writeFileSync(`${r.specDir}/${TICKET}.spec.ts`, "");
    writeScenes(r.specDir, [
        scene("1-a", { paths: ["app/a.txt"], lines: [{ path: "app/a.txt", line: 15 }, { path: "app/a.txt", line: 3, side: "LEFT" }] }),
        scene("2-b", { paths: ["app/b.txt"], lines: [{ path: "app/b.txt", line: 5 }] }),
        scene("3-none"),
    ]);
    const run = r.node(RECORD, r.specDir, "--base", "main");
    assert.equal(run.status, 0, run.stderr);
    return r;
}

const state = (specDir: string) => JSON.parse(readFileSync(`${specDir}/last-run.json`, "utf8"));

describe("record.ts", () => {
    test("requires --base", () => {
        const r = repo();
        const run = r.node(RECORD, r.specDir);
        assert.notEqual(run.status, 0);
        assert.match(run.stderr, /--base is required/);
    });

    test("records HEAD, the merge base and every scene, and pins the commit", () => {
        const r = recordedRun();
        const s = state(r.specDir);
        assert.equal(s.sha, r.git("rev-parse", "HEAD"));
        assert.equal(s.mergeBase, r.git("merge-base", "main", "HEAD"));
        assert.equal(s.beforeAfter, false);
        assert.deepEqual(Object.keys(s.scenes), ["1-a", "2-b", "3-none"]);
        assert.equal(r.git("rev-parse", `refs/playwright/${TICKET}`), s.sha);
    });

    test("uncommitted edits get a stash commit; --changed keeps the other scenes' records", () => {
        const r = recordedRun();
        const first = state(r.specDir);
        r.write("app/a.txt", "dirty\n");
        writeFileSync(`${r.specDir}/section.md`, "section");
        const run = r.node(RECORD, r.specDir, "--base", "main", "--before-after", "--changed", "1-a", "--jira", "https://jira/c/2", "--section", `${r.specDir}/section.md`);
        assert.equal(run.status, 0, run.stderr);
        const s = state(r.specDir);
        assert.notEqual(s.sha, r.git("rev-parse", "HEAD"));
        assert.equal(s.beforeAfter, true);
        assert.deepEqual(s.scenes["1-a"], { sha: s.sha, lines: first.scenes["1-a"].lines, jira: "https://jira/c/2" });
        assert.equal(s.scenes["2-b"].sha, first.sha);
        assert.equal(readFileSync(`${r.specDir}/last-section.md`, "utf8"), "section");
        assert.match(run.stdout, /^recorded 3 scene\(s\) at /);
    });

    test("no scenes.json records a run with no scenes", () => {
        const r = recordedRun();
        rmSync(`${r.specDir}/shots`, { recursive: true });
        assert.equal(r.node(RECORD, r.specDir, "--base", "main").status, 0);
        assert.deepEqual(state(r.specDir).scenes, {});
    });
});

describe("delta.ts MODE=full", () => {
    const cases: [string, (r: ReturnType<typeof recordedRun>) => string[], RegExp][] = [
        ["no record", (r) => (rmSync(`${r.specDir}/last-run.json`), []), /no earlier run recorded/],
        ["spec gone", (r) => (rmSync(`${r.specDir}/${TICKET}.spec.ts`), []), /spec or scenes are gone/],
        ["scenes gone", (r) => (rmSync(`${r.specDir}/shots/scenes.json`), []), /spec or scenes are gone/],
        ["commit gone", (r) => {
            writeFileSync(`${r.specDir}/last-run.json`, JSON.stringify({ ...state(r.specDir), sha: "0".repeat(40) }));
            return [];
        }, /recorded commit 0{40} is gone/],
        ["base moved", (r) => (r.git("branch", "develop", "main"), ["--base", "develop"]), /base moved from main to develop/],
        ["before/after on a plain record", () => ["--before-after"], /before\/after asked for/],
    ];
    for (const [name, setup, reason] of cases) {
        test(name, () => {
            const r = recordedRun();
            const run = r.node(DELTA, r.specDir, ...setup(r));
            assert.equal(run.status, 0, run.stderr);
            assert.match(run.stdout, /^MODE=full\nREASON=/);
            assert.match(run.stdout, reason);
        });
    }
});

describe("delta.ts", () => {
    test("nothing changed: MODE=none, every scene kept", () => {
        const r = recordedRun();
        const run = r.node(DELTA, r.specDir, "--base", "main");
        assert.equal(run.status, 0, run.stderr);
        assert.match(run.stdout, /^MODE=none\nBEFORE_AFTER=no\n/);
        assert.match(run.stdout, /CHANGED \(PR files edited since the last run\):\n {2}\(none\)/);
        assert.match(run.stdout, /keep  1-a  test 1-a\n {2}keep  2-b  test 2-b\n {2}keep  3-none  test 3-none/);
        assert.doesNotMatch(run.stdout, /UNMAPPED|LINES/);
    });

    test("edits since the record: reruns, unmapped files, moved lines, and base merges ignored", () => {
        const r = recordedRun();
        // A change on main merged in is not this PR's behaviour.
        r.git("checkout", "-q", "main");
        r.write("app/other.txt", "main edit\n");
        r.commit("main edit");
        r.git("checkout", "-q", "feature");
        r.git("merge", "-q", "--no-edit", "main");
        r.write("app/a.txt", `new 1\nnew 2\n${readFileSync(`${r.dir}/app/a.txt`, "utf8")}`);
        r.write("app/b.txt", lines(20).replace("line 5\n", "line 5 rewritten\n"));
        r.commit("more");
        r.write("app/c.txt", "uncommitted\n");
        const recorded = Object.values(JSON.parse(readFileSync(`${r.specDir}/shots/scenes.json`, "utf8"))) as ReturnType<typeof scene>[];
        writeScenes(r.specDir, [...recorded, scene("4-new", { paths: ["app/zzz.txt"] })]);
        writeFileSync(`${r.specDir}/results.json`, JSON.stringify(report([["test 3-none", false, "boom"], ["test 1-a", true]])));

        const run = r.node(DELTA, r.specDir, "--base", "main");
        assert.equal(run.status, 0, run.stderr);
        const out = run.stdout;
        assert.match(out, /^MODE=partial\n/);
        assert.match(out, /NOW=\w+ \(\+uncommitted\)/);
        assert.match(out, /CHANGED \(PR files edited since the last run\):\n {2}app\/a\.txt\n {2}app\/b\.txt\n {2}app\/c\.txt\n/);
        assert.doesNotMatch(out, /other\.txt/);
        assert.match(out, /rerun 1-a  test 1-a {2}\(app\/a\.txt\)/);
        assert.match(out, /rerun 2-b  test 2-b {2}\(app\/b\.txt\)/);
        assert.match(out, /rerun 3-none  test 3-none {2}\(lists no paths; failed last run\)/);
        assert.match(out, /rerun 4-new  test 4-new {2}\(not in the last record\)/);
        assert.match(out, /UNMAPPED \(no scene lists it; new behaviour\?\):\n {2}app\/c\.txt/);
        assert.match(out, /1-a app\/a\.txt:15 → 17\n/);
        assert.match(out, /2-b app\/b\.txt:5 sits in an edited hunk/);
        assert.doesNotMatch(out, /app\/a\.txt:3/);

        const saved = JSON.parse(readFileSync(`${r.specDir}/shots/scenes.json`, "utf8"));
        assert.deepEqual(saved["1-a"].lines, [{ path: "app/a.txt", line: 17 }, { path: "app/a.txt", line: 3, side: "LEFT" }]);
        assert.deepEqual(saved["2-b"].lines, [{ path: "app/b.txt", line: 5 }]);

        // Safe to rerun: it starts from the recorded lines again.
        assert.equal(r.node(DELTA, r.specDir, "--base", "main").stdout, out);
        assert.ok(existsSync(`${r.specDir}/last-run.json`));
    });
});
