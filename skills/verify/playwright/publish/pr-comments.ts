// Posts each scene's image as a review comment on the diff lines it demonstrates (the scene's `lines`),
// reusing the uploads already in the PR description, after deleting this skill's comments from the
// previous run. Run it after pr-body.sh.
// Usage (from the repo root): node pr-comments.ts <spec dir>
// Exits 1 without posting when local HEAD isn't the PR's head (line numbers would point at the wrong
// code), and prints GitHub's error on a 422 (a line outside the diff's hunks rejects the whole review).
import { execFileSync } from "node:child_process";
import { resolve } from "node:path";

import { mark, outcomes, resultsFile, scenes } from "../../playwright-harness/harness/results.ts";

const MARKER = "<!-- pr-playwright:";

const gh = (args: string[], input?: string) => execFileSync("gh", args, { encoding: "utf8", input });

const specDir = resolve(process.argv[2] ?? ".");
const file = resultsFile(specDir);
if (!file) throw new Error(`no results.json under ${specDir}: run the specs with run.sh first`);
const ran = outcomes(file);
const withLines = scenes(specDir, ran).filter((scene) => scene.lines?.length);
if (!withLines.length) {
    console.log("no scene has `lines`; nothing to post");
    process.exit(0);
}

const pr = JSON.parse(gh(["pr", "view", "--json", "number,headRefOid,body"])) as {
    number: number;
    headRefOid: string;
    body: string;
};
const head = execFileSync("git", ["rev-parse", "HEAD"], { encoding: "utf8" }).trim();
if (head !== pr.headRefOid) {
    console.error(`local HEAD ${head} isn't the PR's head ${pr.headRefOid}; push first. No comments posted.`);
    process.exit(1);
}

// Uploaded embeds in the description, by alt text (writeup.ts uses the scene title).
const urls = new Map<string, string>();
for (const [, alt, url] of pr.body.matchAll(/!\[([^\]]*)\]\((https:\/\/github\.com\/user-attachments\/assets\/[^)\s]+)\)/g)) {
    if (!urls.has(alt)) urls.set(alt, url);
}

const me = gh(["api", "user", "-q", ".login"]).trim();
const old = gh([
    "api", "--paginate", `repos/{owner}/{repo}/pulls/${pr.number}/comments`,
    "-q", `.[] | select(.user.login == "${me}" and (.body | contains("${MARKER}"))) | .id`,
]).split("\n").filter(Boolean);
for (const id of old) gh(["api", "-X", "DELETE", `repos/{owner}/{repo}/pulls/comments/${id}`]);

const comments = withLines.flatMap((scene) => {
    const url = urls.get(scene.title);
    if (!url && !scene.evidence) console.error(`no uploaded image with alt "${scene.title}" in the PR description; posting text only`);
    const image = url ? `[![${scene.title}](${url})](${url})` : "";
    const body = [
        `${MARKER}${scene.key} -->`,
        `**${mark(ran.find((o) => o.title === scene.test))} ${scene.title}**`,
        image,
        `Before: ${scene.before} → After: ${scene.after}`,
        scene.evidence ? `Evidence (no screenshot): ${scene.evidence}` : "",
    ].filter(Boolean).join("\n\n");
    return scene.lines!.map(({ path, line, side }) => ({ path, line, side: side ?? "RIGHT", body }));
});

try {
    gh(
        ["api", `repos/{owner}/{repo}/pulls/${pr.number}/reviews`, "--input", "-"],
        JSON.stringify({ commit_id: pr.headRefOid, event: "COMMENT", comments })
    );
} catch (error) {
    console.error((error as { stdout?: string }).stdout || error);
    console.error("lines posted:", JSON.stringify(comments.map(({ path, line, side }) => ({ path, line, side }))));
    process.exit(1);
}
console.log(`deleted ${old.length} old comment(s); posted ${comments.length} on ${withLines.length} scene(s)`);
