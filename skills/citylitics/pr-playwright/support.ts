// Copied to app/frontend/app/tests/pr/support.ts by setup.sh on every run; edit the
// skill's copy (.claude/skills/pr-playwright/support.ts), never the copy in tests/pr/.
import { execFileSync } from "node:child_process";
import { existsSync, mkdirSync, readFileSync } from "node:fs";
import { dirname } from "node:path";

import { expect, test } from "@playwright/test";
import type { Page } from "@playwright/test";

import { loginWithCredentials } from "../helpers.ts";

export const USERS = {
    staff: { email: "devops@citylitics.com", teamId: 1 },
    user: { email: "market-sales-demo@citylitics.com", teamId: 995 },
} as const;

export type Role = keyof typeof USERS;

// The API isn't proxied through the :3000 dev server; call Django directly.
export const API_BASE = "http://localhost";

const LOCAL_PASSWORD = "localpassword";
const REPO_ROOT = execFileSync("git", ["rev-parse", "--show-toplevel"], {
    encoding: "utf8",
}).trim();
const RESET_PASSWORD_SCRIPT = `${REPO_ROOT}/.claude/skills/pr-playwright/reset-local-password.sh`;

const sessionFile = (role: Role) => `${REPO_ROOT}/app/frontend/app/tests/pr/.auth/${role}.json`;

// Reuses a saved session cookie because the login throttle allows only 40 attempts/hour.
export async function loginAs(page: Page, role: Role): Promise<void> {
    const context = page.context();
    if (existsSync(sessionFile(role))) {
        const { cookies } = JSON.parse(readFileSync(sessionFile(role), "utf8"));
        await context.addCookies(cookies);
        if ((await page.request.get(`${API_BASE}/api/rest-auth/user/`)).ok()) return;
        await context.clearCookies();
    }
    await loginThroughUi(page, USERS[role].email);
    mkdirSync(dirname(sessionFile(role)), { recursive: true });
    await context.storageState({ path: sessionFile(role) });
}

// Recovers once from each local-only failure: a restored real hash, or a tripped throttle.
async function loginThroughUi(page: Page, email: string): Promise<void> {
    const recovered = new Set<string>();
    for (;;) {
        await loginWithCredentials(page, email, LOCAL_PASSWORD);
        const outcome = await Promise.race([
            page
                .waitForURL((url) => !url.pathname.startsWith("/login"), {
                    timeout: 30_000,
                })
                .then(() => "signed-in"),
            page
                .getByText("The email or password provided is not correct")
                .waitFor({ timeout: 30_000 })
                .then(() => "rejected"),
            page
                .getByText("Too many login attempts")
                .waitFor({ timeout: 30_000 })
                .then(() => "throttled"),
        ]);
        if (outcome === "signed-in") return;
        if (recovered.has(outcome)) {
            throw new Error(`${email} is still ${outcome} after recovering once`);
        }
        recovered.add(outcome);
        if (outcome === "rejected") {
            execFileSync(RESET_PASSWORD_SCRIPT, [email], { stdio: "inherit" });
        } else {
            djangoShell(`from django.core.cache import cache\ncache.delete_pattern("throttle_login_*")\n`);
        }
    }
}

// Runs Python in `manage.py shell` against the local DB; returns stdout.
export function djangoShell(code: string): string {
    return execFileSync(
        "docker",
        ["exec", "-i", "local-dev-django-1", "python", "manage.py", "shell"],
        { input: code, encoding: "utf8" }
    );
}

// Parses the last stdout line, so the snippet should end with `print(json.dumps(...))`.
export function djangoJson<T>(code: string): T {
    const lines = djangoShell(code).trim().split("\n");
    return JSON.parse(lines[lines.length - 1]) as T;
}

// toBeVisible() ignores occlusion, so an open modal can pass the assertion yet hide
// the change from the screenshot; call this before an "after" checkpoint.
export async function dismissDialogs(page: Page): Promise<void> {
    const openDialogs = page.getByRole("dialog").filter({ visible: true });
    for (let attempt = 0; attempt < 3 && (await openDialogs.count()) > 0; attempt++) {
        await page.keyboard.press("Escape");
        await page.waitForTimeout(500);
    }
    await expect(openDialogs).toHaveCount(0);
}

// A named screenshot attached to the HTML report, for eyeballing each "Then".
export async function checkpoint(page: Page, name: string): Promise<void> {
    await test.info().attach(name, {
        body: await page.screenshot({ fullPage: true }),
        contentType: "image/png",
    });
}
