import assert from "node:assert/strict";
import { join } from "node:path";
import { test } from "node:test";

import { repo } from "./playwright_helpers.ts";

test("repo() commits to its temp repo while a git hook's GIT_DIR points elsewhere", () => {
    const hooked = repo();
    hooked.write("hooked.txt", "hooked\n");
    hooked.commit("hooked root");
    process.env.GIT_DIR = join(hooked.dir, ".git");
    process.env.GIT_INDEX_FILE = join(hooked.dir, ".git/index");
    try {
        const temp = repo();
        temp.write("temp.txt", "temp\n");
        temp.commit("temp root");
        assert.equal(temp.git("log", "--format=%s"), "temp root");
        assert.equal(hooked.git("log", "--format=%s"), "hooked root");
    } finally {
        delete process.env.GIT_DIR;
        delete process.env.GIT_INDEX_FILE;
    }
});
