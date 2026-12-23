export const meta = {
  name: "review-my-prs",
  description:
    "Run review-and-fix-pr on each of my open PRs in the current repo that has new commits since its last review",
  whenToUse:
    'To review all your open PRs in one go. args: {prs?: [123], quietMinutes?: 15, dryRun?: true, scriptsDir?: "~/.claude/workflows/scripts"}',
  phases: [
    { title: "List", detail: "scripts/review_queue.py picks unreviewed PRs; no model judgement" },
    { title: "Review", detail: "one review-and-fix-pr agent per PR, returning counts only" },
  ],
};

const opts = args ?? {};
// The workflow runs in the target repo, so its helper scripts are found where the workflows are installed.
const SCRIPTS = opts.scriptsDir ?? "~/.claude/workflows/scripts";

const QUEUE = {
  type: "object",
  properties: {
    review: {
      type: "array",
      items: {
        type: "object",
        properties: {
          number: { type: "number" },
          branch: { type: "string" },
          title: { type: "string" },
          reason: { type: "string" },
        },
        required: ["number", "branch", "title", "reason"],
      },
    },
    skipped: {
      type: "array",
      items: {
        type: "object",
        properties: { number: { type: "number" }, reason: { type: "string" } },
        required: ["number", "reason"],
      },
    },
  },
  required: ["review", "skipped"],
};

const RESULT = {
  type: "object",
  properties: {
    verdict: { enum: ["Ready to merge", "Changes needed", "Incomplete", "Not reviewed"] },
    fixed: { type: "number" },
    notFixed: {
      type: "array",
      items: { type: "string" },
      description: "one line per Not fixed finding: severity, what, file",
    },
    dismissed: { type: "number" },
    commentUrl: { type: "string" },
    note: { type: "string", description: 'why it was not reviewed or not pushed, else ""' },
  },
  required: ["verdict", "fixed", "notFixed", "dismissed", "commentUrl", "note"],
};

phase("List");
const quiet = opts.quietMinutes ?? 15;
const queue = await agent(
  `From the repo root, run \`python3 ${SCRIPTS}/review_queue.py --quiet-minutes ${quiet} ${(opts.prs ?? []).join(" ")}\` and return its JSON as is.
If the script is missing, stop and say where you looked. Do nothing else.`,
  { label: "list", schema: QUEUE, effort: "low" },
);
if (!queue) throw new Error("The list agent returned nothing.");

for (const s of queue.skipped) log(`Skip #${s.number}: ${s.reason}`);
if (opts.dryRun || queue.review.length === 0) return queue;

phase("Review");
const results = await parallel(
  queue.review.map(
    (p) => () =>
      agent(
        `Run the review-and-fix-pr skill on PR #${p.number} (branch ${p.branch}, "${p.title}"). It needs review because: ${p.reason}.
Let it fix, push and comment as it normally does.
If another session is working on the branch (its worktree has uncommitted changes, or ListAgents shows a session in it), skip the review: verdict "Not reviewed" and say why in note.
Return only the counts and the Not fixed rows, not the full tables.`,
        { label: `review:#${p.number}`, phase: "Review", schema: RESULT },
      ).then((r) => ({
        number: p.number,
        title: p.title,
        ...(r ?? {
          verdict: "Not reviewed",
          fixed: 0,
          notFixed: [],
          dismissed: 0,
          commentUrl: "",
          note: "The review agent returned nothing.",
        }),
      })),
  ),
);

return { reviewed: results, skipped: queue.skipped };
