export const meta = {
  name: "deepen-modules",
  description:
    "Find Strong deepening opportunities, implement each as one commit, repeat until none are left, then open one stacked PR per commit or push to main",
  whenToUse:
    'When you want /improve-codebase-architecture run to the end without the grilling. args: {issue?: 123, focus?: "a module or pain point", maxRounds?: 5, ship?: "pr" | "main", dryRun?: true}. A GitHub issue number names the branches, links the PRs and gets a Not done comment. ship "main" (for repos that take direct pushes) reviews the branch and pushes it to main instead of opening PRs. dryRun explores once.',
  phases: [
    { title: "Setup", detail: "one worktree and branch for every round" },
    { title: "Explore", detail: "a fresh agent per round lists candidates by strength" },
    {
      title: "Implement",
      detail: "one agent per Strong candidate, in turn: design, TDD, check, commit",
    },
    { title: "Issue", detail: "with an issue, comment the dropped and weaker candidates under Not done" },
    { title: "PR", detail: "ship pr: one stacked PR per commit with gh stack, else one PR" },
    {
      title: "Review",
      detail: "ship pr: /review-pr on each PR, bottom first; ship main: one review of the branch",
    },
    { title: "Merge", detail: "ship main: rebase on origin/main, check, push to main" },
  ],
};

const opts = args ?? {};
const MAX_ROUNDS = opts.maxRounds ?? 5;
if (opts.issue !== undefined && !(Number.isInteger(opts.issue) && opts.issue > 0))
  throw new Error(`args.issue must be a GitHub issue number, got ${JSON.stringify(opts.issue)}.`);
const SHIP = opts.ship ?? "pr";
if (SHIP !== "pr" && SHIP !== "main")
  throw new Error(`args.ship must be "pr" or "main", got ${JSON.stringify(opts.ship)}.`);
const BRANCH = opts.issue ? `${opts.issue}-deepen-modules` : "deepen-modules";
const LAYER_PREFIX = opts.issue ? `${opts.issue}-deepen` : "deepen";

const FACTS = `Read the repo's facts first; a missing file means its default:
- check command: docs/agents/checks.md, else the repo's AGENTS.md or CLAUDE.md (default: \`make check\` when \`make -n check\` succeeds, else none)
- worktree setup command: docs/agents/worktrees.md (default: none)
- domain docs: docs/agents/domain.md (default: GLOSSARY.md and docs/adr/ at the root)`;
const VOCAB = `Load the codebase-design skill and use its terms exactly (module, interface, depth, seam, adapter, leverage, locality).
Name domain concepts with the glossary's terms. Do not re-litigate a decision an ADR in the domain docs records.`;

const CANDIDATES = {
  type: "object",
  properties: {
    candidates: {
      type: "array",
      items: {
        type: "object",
        properties: {
          title: { type: "string" },
          files: { type: "array", items: { type: "string" } },
          problem: { type: "string" },
          solution: { type: "string" },
          benefits: { type: "string" },
          strength: { enum: ["Strong", "Worth exploring", "Speculative"] },
          ratingReason: { type: "string" },
          adrConflict: { type: "string" },
        },
        required: [
          "title",
          "files",
          "problem",
          "solution",
          "benefits",
          "strength",
          "ratingReason",
          "adrConflict",
        ],
      },
    },
  },
  required: ["candidates"],
};

const IMPLEMENTED = {
  type: "object",
  properties: {
    status: { enum: ["implemented", "stale", "rejected", "failed"] },
    commit: { type: "string" },
    summary: { type: "string" },
    reason: { type: "string" },
  },
  required: ["status", "commit", "summary", "reason"],
};

const WORKTREE = {
  type: "object",
  properties: {
    worktree: { type: "string" },
    branch: { type: "string" },
    head: { type: "string" },
  },
  required: ["worktree", "branch", "head"],
};

const MERGED = {
  type: "object",
  properties: {
    pushed: { type: "boolean" },
    mainSha: { type: "string" },
    reason: { type: "string" },
  },
  required: ["pushed", "mainSha", "reason"],
};

const PRS = {
  type: "object",
  properties: {
    stacked: { type: "boolean" },
    prs: {
      type: "array",
      items: {
        type: "object",
        properties: { url: { type: "string" }, branch: { type: "string" } },
        required: ["url", "branch"],
      },
    },
  },
  required: ["stacked", "prs"],
};

phase("Setup");
let where = "the current checkout (read only: dryRun)";
let tree = null;
if (!opts.dryRun) {
  tree = await agent(
    `${FACTS}

Create a git worktree off a fresh origin/main (\`git fetch origin main\`, then branch from FETCH_HEAD)
on branch ${BRANCH}, beside the current checkout. If that branch already exists, add a numeric suffix (-2, -3, …).
Run the worktree setup command in it. Return its absolute path, the branch name, and its HEAD SHA. Change nothing else.`,
    { label: "setup:worktree", schema: WORKTREE, effort: "low" },
  );
  if (!tree) throw new Error("The setup agent returned nothing.");
  where = `the worktree ${tree.worktree} (branch ${tree.branch})`;
}

// Every round explores the refactored branch, so it sees earlier rounds' work.
const done = [];
const dropped = [];
const notStrong = new Map();
const seen = new Set();
const keyOf = (c) => c.title.trim().toLowerCase();
let head = tree?.head;
let stoppedBecause = `hit maxRounds (${MAX_ROUNDS})`;

for (let round = 1; round <= MAX_ROUNDS; round++) {
  const history = [
    ...done.map((d) => `- implemented: ${d.title}`),
    ...dropped.map((d) => `- ${d.status}: ${d.title} (${d.reason})`),
  ].join("\n");
  const found = await agent(
    `${FACTS}

Work read-only in ${where}. Find deepening opportunities: refactors that turn shallow modules into deep ones,
for testability and AI-navigability. ${VOCAB}

Scope: ${opts.focus ? `the user named this direction, so take it: ${opts.focus}` : "walk back a good stretch of `git log --oneline` and let the hot spots pull your attention first; widen the net when changes are scattered."}
Explore organically and note friction:
- one concept that needs bouncing between many small modules
- shallow modules, whose interface is nearly as complex as the implementation
- pure functions extracted only for tests, while the bugs hide in how they are called (no locality)
- tightly coupled modules that leak across their seams
- code that is untested, or hard to test through its current interface
Apply the deletion test to each suspect: would deleting it concentrate complexity, or just move it?

Rate each candidate. Strong: the deletion test concentrates complexity, the change is safe to make without a person's
decision, and tests can go through the new interface. Anything that needs a product or ownership decision is at most Worth exploring.
In ratingReason, say in one sentence why the candidate earns its rating; for a weaker one, name what keeps it from Strong.
Fill adrConflict with the ADR a candidate contradicts and why it is worth reopening, or "".
${history ? `Earlier rounds handled these. Do not propose them again, nor the same change under a new name:\n${history}` : ""}
Return every candidate you find, Strong or not. Return an empty list when nothing is left.`,
    { label: `explore:round-${round}`, phase: "Explore", schema: CANDIDATES },
  );
  if (!found) throw new Error(`The round ${round} explore agent returned nothing.`);

  const fresh = found.candidates.filter((c) => !seen.has(keyOf(c)));
  for (const c of fresh.filter((c) => c.strength !== "Strong")) notStrong.set(keyOf(c), c);
  const strong = fresh.filter(
    (c, i) => c.strength === "Strong" && fresh.findIndex((o) => keyOf(o) === keyOf(c)) === i,
  );
  log(`Round ${round}: ${strong.length} new Strong of ${found.candidates.length} candidates`);
  if (opts.dryRun) {
    const why = strong.length ? "dryRun explores one round" : "no new Strong candidates";
    return { strong, notStrong: [...notStrong.values()], stoppedBecause: why };
  }
  if (strong.length === 0) {
    stoppedBecause = "no new Strong candidates";
    break;
  }

  // One worktree, in turn: deepening refactors overlap, and each builds on the last one's commit.
  for (const c of strong) {
    seen.add(keyOf(c));
    notStrong.delete(keyOf(c));
    const result = await agent(
      `${FACTS}

Work only in ${where}. Implement this deepening opportunity:
${JSON.stringify(c, null, 2)}

1. Re-read the files: an earlier refactor in this run may have changed them. If the problem is gone, stop with status stale.
   If a closer look fails the deletion test, or the change needs a person's decision, stop with status rejected and say why.
2. Design the deepened module's interface. ${VOCAB}
   A new concept name goes into the glossary that the domain docs name (create it if missing), in the format of the
   domain-modeling skill's GLOSSARY-FORMAT.md; a sharper meaning of an existing term updates it there.
3. Refactor test-first with the tdd skill. Test through the new interface; delete tests of the old shallow
   modules once the new interface's tests cover that behaviour.
4. Run the check command until it passes.
5. Make exactly one conventional \`refactor\` commit for this candidate (squash any TDD commits), staging only your paths. Do not push.
Return the commit SHA ("" if you made none), a one-line summary, and the reason for any status but implemented ("" otherwise).`,
      { label: `implement:${c.title}`, phase: "Implement", schema: IMPLEMENTED },
    );
    const outcome = result ?? {
      status: "failed",
      commit: "",
      summary: "",
      reason: "The agent returned nothing.",
    };
    log(`${outcome.status}: ${c.title}${outcome.reason ? ` (${outcome.reason})` : ""}`);
    if (outcome.status === "implemented") {
      done.push({ title: c.title, ...outcome });
      head = outcome.commit;
      continue;
    }
    dropped.push({ title: c.title, ...outcome });
    // The next candidate builds on this worktree, so a half-done attempt must not leak into it.
    await agent(
      `In ${tree.worktree}, run \`git reset --hard ${head}\` and then \`git clean -fd\`, so HEAD is ${head} and \`git status\` is clean.
Change nothing else. Return "" when done.`,
      { label: `restore:${c.title}`, phase: "Implement", effort: "low" },
    );
  }
}
if (!stoppedBecause.startsWith("no new"))
  log(`Stopped: ${stoppedBecause}. To continue, run again${opts.issue ? " with a new issue" : ""}.`);

const report = {
  implemented: done,
  dropped,
  notStrong: [...notStrong.values()],
  stoppedBecause,
  ...tree,
};
const notDone = [
  ...dropped.map((d) => `- ${d.status}: ${d.title} (${d.reason})`),
  ...report.notStrong.map((c) => `- ${c.strength}: ${c.title} (${c.ratingReason})`),
].join("\n");
if (notDone && opts.issue) {
  // The issue keeps the list even when the run opens no PR.
  await agent(
    `Comment on GitHub issue #${opts.issue} in the current repo (\`gh repo view --json nameWithOwner --jq .nameWithOwner\`).
Use \`gh api --method POST repos/<repo>/issues/${opts.issue}/comments -F body=@<file>\`, never \`gh issue\`, which uses GraphQL.
The body is a "## Not done" heading, then these lines as written:
${notDone}
If #${opts.issue} does not exist, change nothing and say so. Return "" when done.`,
    { label: "issue:not-done", phase: "Issue", effort: "low" },
  );
}
if (done.length === 0) return report;
const layers = done.map((d, i) => `${i + 1}. ${d.commit} ${d.title}: ${d.summary}`).join("\n");

if (SHIP === "main") {
  // No PR means no reviewer, so a fresh agent reviews before anything reaches main.
  phase("Review");
  const review = await agent(
    `${FACTS}

Work only in ${where}. Review the branch since \`git merge-base HEAD FETCH_HEAD\` (run \`git fetch origin main\` first)
with the code-review skill. The commits, oldest first:
${layers}

Fix each real finding as its own conventional commit, staging only your paths; dismiss style nits. Run the check command
until it passes. Do not push. Return the fixed, unfixed and dismissed findings as short lists.`,
    { label: "review:branch", phase: "Review" },
  );

  phase("Merge");
  const merged = await agent(
    `${FACTS}

Work only in ${where}. Put this branch on main without a PR:
1. \`git fetch origin main\`, then \`git rebase FETCH_HEAD\`. On a conflict you cannot resolve with certainty,
   run \`git rebase --abort\` and stop with pushed false.
2. Run the check command until it passes. If it will not pass, stop with pushed false.
3. Run \`git push origin HEAD:main\`, letting the hooks run. Read the result with \`grep -E -- '->|rejected|error:'\`.
   If it was rejected because main moved, repeat from step 1 once. If a ruleset or branch protection blocks the push,
   push ${tree.branch} by name instead and stop with pushed false, saying so.
Never force push. Return pushed, the new main SHA ("" if not pushed), and the reason when not pushed ("" otherwise).`,
    { label: "merge:main", phase: "Merge", schema: MERGED },
  );
  if (merged?.pushed)
    log(`Pushed to main at ${merged.mainSha}. Remove ${tree.worktree} when you are done with it.`);
  return { ...report, review, merged };
}

phase("PR");
const opened = await agent(
  `In ${where}, open one PR per commit as a stack, bottom first${opts.issue ? `, for issue #${opts.issue}` : ""}. The commits, oldest first:
${layers}

Read the gh-stack skill if you have it. Always pass the non-interactive flags below; bare \`gh stack\` commands open a prompt and hang.
1. Run \`gh stack --help\`. If it fails, or a later \`gh stack\` command exits 9 (stacked PRs are off for the repo), skip to step 5.
2. For commit N, run \`git branch ${LAYER_PREFIX}-<N>-<slug> <sha>\`, with a short slug from its title.
3. Run \`gh stack init <branch 1> <branch 2> …\` (bottom to top), then \`gh stack submit --auto --open --remote origin\`.
4. Check out each branch, then fill its PR's body with the create-pr skill. Title each with its commit subject.${opts.issue ? ` Put \`Part of #${opts.issue}\` in each body.` : ""}
   Say "Layer N of M" in each summary. Return the PRs bottom first, with stacked true.
5. Without gh stack: push ${tree.branch} by name and open one PR for it with the create-pr skill.
   List each commit in the body so a reviewer can step through. Return that one PR with stacked false.
Let the hooks run.`,
  { label: "pr:open", phase: "PR", schema: PRS },
);
if (!opened || opened.prs.length === 0) return report;

phase("Review");
// Bottom first: a fix to a lower layer must reach the layers above before they are reviewed.
const reviews = [];
for (const [i, pr] of opened.prs.entries()) {
  const restack = opened.stacked
    ? `This PR is layer ${i + 1} of ${opened.prs.length} in a gh stack. Check out its branch with \`gh stack checkout ${pr.branch}\`.
After you push fixes, run \`gh stack rebase --upstack\`, then \`gh stack push --remote origin\`, so the layers above build on them.
Review only this layer's diff.`
    : "";
  // A fresh agent reviews so the review is not anchored on the implementers' reasoning.
  const review = await agent(
    `Run the review-pr skill on ${pr.url} (worktree ${tree.worktree}${opts.issue ? `, issue #${opts.issue}` : ""}).
${restack}
Let it fix and push the real findings. Return its fixed, unfixed and dismissed tables.`,
    { label: `review:${pr.branch}`, phase: "Review" },
  );
  reviews.push({ ...pr, review });
}

return { ...report, stacked: opened.stacked, reviews };
