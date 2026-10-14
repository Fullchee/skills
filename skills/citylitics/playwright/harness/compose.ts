// Lays <specDir>/shots/before/<key>.png beside shots/after/<key>.png with the captions that
// shoot() recorded in shots/scenes.json; writes side-by-side/<key>.png and side-by-side/index.html.
// An evidence() scene has no PNG: index.html shows its saved JSON per side, and it gets no side-by-side.
// Usage (from app/frontend/app): node tests/pr/compose.ts tests/pr/<TICKET> [title]
import { existsSync, mkdirSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";

import { chromium } from "@playwright/test";

import type { Scene } from "./support.ts";

const specDir = resolve(process.argv[2] ?? ".");
const heading = process.argv[3] ?? specDir.split("/").pop();
const out = `${specDir}/side-by-side`;
const index = `${specDir}/shots/scenes.json`;
if (!existsSync(index)) throw new Error(`${index} missing: call shoot() in the spec and run with PR_PHASE set`);
const scenes: Scene[] = Object.values(JSON.parse(readFileSync(index, "utf8")) as Record<string, Scene>).sort(
    (a, b) => a.key.localeCompare(b.key, undefined, { numeric: true })
);

const dataUrl = (path: string) =>
    existsSync(path) ? `data:image/png;base64,${readFileSync(path).toString("base64")}` : "";

const escape = (text: string) =>
    text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

const json = (path: string) => (existsSync(path) ? `<pre>${escape(readFileSync(path, "utf8"))}</pre>` : "");

const column = (phase: "before" | "after", scene: Scene) => {
    const shot = `${specDir}/shots/${phase}/${scene.key}`;
    const image = dataUrl(`${shot}.png`);
    const body = image ? `<img src="${image}">` : json(`${shot}.json`) || `<div class="missing">no ${phase} screenshot</div>`;
    return `
    <div class="col ${phase}">
        <div class="head">${phase === "before" ? "BEFORE · base" : "AFTER · this PR"}</div>
        <div class="caption">${escape(scene[phase])}</div>
        ${body}
    </div>`;
};

// The API box answers "who called what, from where" so a JSON screenshot isn't a bare blob.
const apiBox = (scene: Scene) =>
    scene.api
        ? `<dl class="api">
            <dt>Who</dt><dd>${escape(scene.api.who)}</dd>
            <dt>Call</dt><dd><code>${escape(scene.api.call)}</code></dd>
            <dt>From</dt><dd>${escape(scene.api.from)}</dd>
        </dl>`
        : "";

const stepList = (scene: Scene) =>
    scene.steps?.length ? `<ol class="steps">${scene.steps.map((s) => `<li>${escape(s)}</li>`).join("")}</ol>` : "";

const panel = (scene: Scene) => `
    <section>
        <h2>${escape(scene.title)}</h2>
        ${stepList(scene)}
        ${apiBox(scene)}
        <div class="row">
            ${column("before", scene)}
            ${column("after", scene)}
        </div>
    </section>`;

const page = (body: string) => `<!doctype html><html><head><meta charset="utf-8"><style>
    body { margin: 0; padding: 24px; font: 14px -apple-system, system-ui, sans-serif; background: #f4f5f7; color: #1d1d1f; }
    h1 { margin: 0 0 16px; font-size: 20px; }
    section { margin-bottom: 32px; }
    h2 { font-size: 17px; margin: 0 0 12px; }
    .steps { margin: 0 0 12px; padding-left: 22px; line-height: 1.5; }
    .api { display: grid; grid-template-columns: max-content 1fr; gap: 4px 12px; margin: 0 0 12px; padding: 10px 12px; background: #fff; border-left: 4px solid #1565c0; border-radius: 4px; }
    .api dt { font-weight: 700; color: #1565c0; }
    .api dd { margin: 0; }
    code { font: 13px ui-monospace, Menlo, monospace; }
    .row { display: flex; gap: 20px; align-items: flex-start; }
    .col { flex: 1; background: #fff; border-radius: 8px; overflow: hidden; box-shadow: 0 1px 3px #0002; }
    .head { padding: 8px 12px; font-weight: 700; letter-spacing: .04em; color: #fff; }
    .before .head { background: #b23b3b; }
    .after .head { background: #2e7d32; }
    .caption { padding: 8px 12px; border-bottom: 1px solid #e5e5e5; background: #fafafa; }
    img { display: block; width: 100%; }
    pre { margin: 0; padding: 8px 12px; font: 12px ui-monospace, Menlo, monospace; white-space: pre-wrap; }
    .missing { padding: 40px; text-align: center; color: #999; }
</style></head><body>${body}</body></html>`;

const title = `<h1>${escape(heading ?? "")}</h1>`;
mkdirSync(out, { recursive: true });
writeFileSync(`${out}/index.html`, page(title + scenes.map(panel).join("")));

const browser = await chromium.launch();
const tab = await browser.newPage({ viewport: { width: 1600, height: 900 } });
const mtime = (path: string) => (existsSync(path) ? statSync(path).mtimeMs : Infinity);
for (const scene of scenes) {
    // A partial re-run leaves the other scenes' shots alone; keeping their side-by-sides byte-identical
    // lets pr-body.sh reuse the earlier upload.
    const png = `${out}/${scene.key}.png`;
    const inputs = ["before", "after"].map((phase) => mtime(`${specDir}/shots/${phase}/${scene.key}.png`));
    if (inputs.every((t) => t === Infinity)) continue; // an evidence() scene: the write-up diffs its JSON
    if (existsSync(png) && Math.max(...inputs) < statSync(png).mtimeMs) continue;
    await tab.setContent(page(title + panel(scene)));
    await tab.screenshot({ path: `${out}/${scene.key}.png`, fullPage: true });
    console.log(`${out}/${scene.key}.png`);
}
await browser.close();
