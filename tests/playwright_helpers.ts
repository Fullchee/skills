// Temp git repos and spec dirs for the playwright script tests: the scripts run as CLIs, as the skills call them.
import { execFileSync, spawnSync } from "node:child_process";
import { mkdirSync, mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";

export const SKILLS = resolve(import.meta.dirname, "../skills/verify");
export const TICKET = "DEV-1";

// A git hook exports GIT_DIR and GIT_INDEX_FILE; inherited, they aim git at the hooked repo instead of the temp one.
const GIT_REPO_VARS = new Set(execFileSync("git", ["rev-parse", "--local-env-vars"], { encoding: "utf8" }).split("\n"));

const tempRepoEnv = (): NodeJS.ProcessEnv =>
    Object.fromEntries(Object.entries(process.env).filter(([name]) => !GIT_REPO_VARS.has(name)));

export interface Repo {
    dir: string;
    specDir: string;
    git: (...args: string[]) => string;
    write: (path: string, text: string) => void;
    commit: (message: string) => string;
    node: (script: string, ...args: string[]) => { status: number | null; stdout: string; stderr: string };
}

export function repo(): Repo {
    const dir = mkdtempSync(join(tmpdir(), "playwright-test-"));
    const git = (...args: string[]) => execFileSync("git", args, { cwd: dir, encoding: "utf8", env: tempRepoEnv() }).trim();
    const write = (path: string, text: string) => {
        mkdirSync(dirname(join(dir, path)), { recursive: true });
        writeFileSync(join(dir, path), text);
    };
    git("init", "-q", "-b", "main");
    git("config", "user.email", "test@example.com");
    git("config", "user.name", "Test");
    git("config", "commit.gpgsign", "false");
    // The spec dir stays untracked, like tests/pr/ in the real repo.
    write(".git/info/exclude", "tests/pr/\n");
    const specDir = join(dir, "tests/pr", TICKET);
    mkdirSync(specDir, { recursive: true });
    return {
        dir,
        specDir,
        git,
        write,
        commit: (message) => {
            git("add", "-A");
            git("commit", "-q", "-m", message);
            return git("rev-parse", "HEAD");
        },
        node: (script, ...args) => {
            const run = spawnSync("node", [join(SKILLS, script), ...args], { cwd: dir, encoding: "utf8", env: tempRepoEnv() });
            return { status: run.status, stdout: run.stdout, stderr: run.stderr };
        },
    };
}

export const lines = (n: number, prefix = "line") => Array.from({ length: n }, (_, i) => `${prefix} ${i + 1}`).join("\n") + "\n";

export function scene(key: string, extra: Record<string, unknown> = {}) {
    return { key, test: `test ${key}`, title: `Scene ${key}`, steps: ["Go to /"], before: "old", after: "new", ...extra };
}

export function writeScenes(specDir: string, scenes: ReturnType<typeof scene>[]) {
    mkdirSync(join(specDir, "shots"), { recursive: true });
    writeFileSync(join(specDir, "shots/scenes.json"), JSON.stringify(Object.fromEntries(scenes.map((s) => [s.key, s])), null, 2));
}

// A Playwright JSON report: one spec per [title, ok, error message?].
export function report(specs: [string, boolean, string?][]) {
    return {
        suites: [
            {
                specs: specs.map(([title, ok, message]) => ({
                    title,
                    ok,
                    tests: [{ results: [message ? { error: { message, location: { file: "/x/DEV-1.spec.ts", line: 7 } } } : {}] }],
                })),
            },
        ],
    };
}
