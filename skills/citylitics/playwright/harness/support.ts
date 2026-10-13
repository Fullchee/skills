// Copied to app/frontend/app/tests/pr/support.ts by setup.sh on every run; edit the
// skill's copy, never the copy in tests/pr/.
import { execFileSync } from "node:child_process";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname } from "node:path";

import { expect, test } from "@playwright/test";
import type { APIResponse, Locator, Page, Response } from "@playwright/test";

export const USERS = {
    staff: { email: "devops@citylitics.com", teamId: 1 },
    user: { email: "market-sales-demo@citylitics.com", teamId: 995 },
} as const;

export type Role = keyof typeof USERS;

const HERE = dirname(new URL(import.meta.url).pathname);

// Written by setup.sh: this checkout's Django container and ports (worktrees run on different ones).
const STACK = JSON.parse(readFileSync(`${HERE}/stack.json`, "utf8")) as {
    container: string;
    apiBase: string;
    webBase: string;
};

// The API isn't proxied through the dev server; call Django directly.
export const API_BASE = STACK.apiBase;

const LOCAL_PASSWORD = "localpassword";
const RESET_PASSWORD_SCRIPT = `${HERE}/reset-local-password.sh`;

const sessionFile = (role: Role) => `${HERE}/.auth/${role}.json`;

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

// Self-contained so the harness doesn't depend on tests/helpers.* (its name and
// type-stripping compatibility vary by branch). "Sign In" is exact to skip "Sign in with Microsoft".
async function submitLogin(page: Page, email: string): Promise<void> {
    await page.goto("/login");
    await page.getByPlaceholder("Work Email Address").fill(email);
    await page.getByPlaceholder("Password").fill(LOCAL_PASSWORD);
    await page.getByRole("button", { name: "Sign In", exact: true }).click();
}

// Recovers once from each local-only failure: a restored real hash, or a tripped throttle.
async function loginThroughUi(page: Page, email: string): Promise<void> {
    const recovered = new Set<string>();
    for (;;) {
        await submitLogin(page, email);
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
            execFileSync(RESET_PASSWORD_SCRIPT, [email], {
                stdio: "inherit",
                env: { ...process.env, DJANGO_CONTAINER: STACK.container },
            });
        } else {
            djangoShell(`from django.core.cache import cache\ncache.delete_pattern("throttle_login_*")\n`);
        }
    }
}

// Runs Python in `manage.py shell` against the local DB; returns stdout.
export function djangoShell(code: string): string {
    return execFileSync(
        "docker",
        ["exec", "-i", STACK.container, "python", "manage.py", "shell"],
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

// Set by before-after.sh: "before" runs against the base branch's frontend, "after" against HEAD.
export const PHASE = process.env.PR_PHASE as "before" | "after" | undefined;

// Who made which request, and where it comes from in the app, for scenes that show an API response.
export interface ApiCall {
    who: string; // role and email whose session cookie made it, e.g. "staff (devops@citylitics.com)"
    call: string; // method and path with query, e.g. "GET /api/target_reports/opportunity/123/"
    from: string; // the page and control that fire it in the app, and how this test made it
}

// A line in the PR's diff that a scene's screenshot shows the effect of; the Publish step posts the
// side-by-side as a review comment there. RIGHT is the PR's version of the file, LEFT the base's.
export interface DiffLine {
    path: string; // repo-relative, e.g. "app/backend/target_reports/views.py"
    line: number; // line number on that side, inside one of the diff's hunks
    side?: "RIGHT" | "LEFT"; // default RIGHT; LEFT only for a deleted line
}

export interface Scene {
    key: string; // file name, e.g. "1-empty-summary"
    title: string;
    steps: string[]; // what the test does, as a person would repeat it: "Log in as user (...)", "Go to /...", "Click ..."
    api?: ApiCall;
    lines?: DiffLine[]; // the changed lines this scene demonstrates
    paths?: string[]; // every PR-changed file on this flow's path; a re-run reshoots the scene when one changes

    before: string; // caption for the base-branch side
    after: string; // caption for this branch's side
}

// What shoot() writes to scenes.json: the scene plus the test that recorded it (so the Publish
// scripts can match it to its pass/fail result).
export interface RecordedScene extends Scene {
    test: string;
}

// Element screenshot attached to the report. The scene (steps, API call, captions) is always
// recorded in <spec dir>/shots/scenes.json for compose.ts and the Publish step, and the PNG goes
// to shots/<PHASE or "plain">/<key>.png. Element shots, because app pages scroll an inner
// container and fullPage cuts off.
export async function shoot(page: Page, target: Locator, scene: Scene): Promise<void> {
    await dismissDialogs(page);
    const label = `${PHASE ?? "shot"}: ${scene.key}`;
    const body = await target.screenshot();
    await test.info().attach(label, { body, contentType: "image/png" });
    const shots = `${dirname(test.info().file)}/shots`;
    mkdirSync(`${shots}/${PHASE ?? "plain"}`, { recursive: true });
    writeFileSync(`${shots}/${PHASE ?? "plain"}/${scene.key}.png`, body);
    const index = `${shots}/scenes.json`;
    const scenes: Record<string, RecordedScene> = existsSync(index)
        ? JSON.parse(readFileSync(index, "utf8"))
        : {};
    scenes[scene.key] = { ...scene, test: test.info().title };
    writeFileSync(index, JSON.stringify(scenes, null, 2));
}

// Outlines every match and tags it with a badge, e.g. red "hidden after" on the before side.
export async function highlight(
    target: Locator,
    { color, note }: { color: string; note: string }
): Promise<number> {
    const elements = await target.elementHandles();
    for (const element of elements) {
        await element.evaluate(
            (el, { color, note }) => {
                const h = el as HTMLElement;
                h.style.outline = `3px solid ${color}`;
                h.style.outlineOffset = "2px";
                h.style.background = `${color}22`;
                const badge = document.createElement("span");
                badge.textContent = note;
                badge.style.cssText = `margin-left:8px;padding:1px 6px;border-radius:4px;font:600 11px sans-serif;color:#fff;background:${color};white-space:nowrap`;
                h.appendChild(badge);
            },
            { color, note }
        );
    }
    return elements.length;
}

// Starts waiting before the action so a fast response can't be missed. 90s covers LLM-backed calls.
export async function responseTo(
    page: Page,
    path: string,
    action: () => Promise<void>,
    method = "POST"
): Promise<Response> {
    const response = page.waitForResponse(
        (r) => r.request().method() === method && r.url().includes(path),
        { timeout: 90_000 }
    );
    await action();
    return response;
}

// page.goto on an API URL renders DRF's browsable API (HTML), not JSON. So this GETs the JSON for
// assertions, then opens the browsable page for the screenshot. The endpoint is called twice.
export async function apiGet(page: Page, path: string): Promise<APIResponse> {
    const url = `${API_BASE}${path}`;
    const response = await page.request.get(url, { headers: { Accept: "application/json" } });
    await page.goto(url);
    return response;
}

// apiGet, then shoots the browsable page's status, headers, and body as the scene.
export async function apiShot(page: Page, path: string, scene: Scene): Promise<APIResponse> {
    const response = await apiGet(page, path);
    await shoot(page, page.locator(".response-info"), scene);
    return response;
}
