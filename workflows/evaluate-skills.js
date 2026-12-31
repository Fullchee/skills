export const meta = {
  name: "evaluate-skills",
  description:
    "Run each skill's task with and without the skill, or with its old and new version, judge the pairs blind, and report what each arm cost",
  whenToUse:
    'When a new model ships, to decide whether a skill earns its context, or to see whether an edit to a skill helped. args: {tag: "2026-12-14", skills?: ["grilling"], reps?: 1, baseline?: "<git ref>", skillsRepo?: "~/personal-projects/skills", scriptsDir?: "~/.claude/workflows/scripts"}. Without baseline, it compares with and without the skill. With baseline, it compares the skill at that ref with the one in skillsRepo now, uncommitted edits included; name the changed skills in skills. A name there can also be one case, such as writing-for-agents/draft-skill. Use reps 3 before you keep, cut or remove a skill: fewer runs give no verdict. Changes nothing outside temp folders.',
  phases: [
    { title: "Setup", detail: "pick the shared plan once, and copy both versions of each skill" },
    { title: "Run", detail: "two agents per skill and rep, one for each arm" },
    { title: "Judge", detail: "one blind judge per pair marks each check pass or fail, with evidence" },
    { title: "Cost", detail: "scripts/skill_cost.py sums each arm's tokens from its transcripts" },
  ],
};

const opts = args ?? {};
if (!/^[\w.-]+$/.test(opts.tag ?? ""))
  throw new Error(
    'Pass args.tag, e.g. {tag: "2026-12-14"}: it marks this run\'s transcripts for the cost step.',
  );
if (opts.baseline !== undefined && !/^\w[\w./~^-]*$/.test(opts.baseline))
  throw new Error('args.baseline must be a git ref, e.g. {baseline: "HEAD~1"}.');
const REPS = opts.reps ?? 1;
const MIN_RUNS_FOR_VERDICT = 3;
// The workflow runs in the target repo, so its helper scripts are found where the workflows are installed.
const SCRIPTS = opts.scriptsDir ?? "~/.claude/workflows/scripts";
const SKILLS_REPO = opts.skillsRepo ?? "~/personal-projects/skills";
const MARK = `EVAL-RUN ${opts.tag}/`;
// The skill under test runs in the first arm, and what it is compared with in the second.
const [TESTED, CONTROL] = opts.baseline ? ["new", "old"] : ["with", "without"];

// Worktrees share refs, so isolation keeps a stray git command off the owner's HEAD but not off their tags and branches.
const SCRATCH =
  "Start every command that runs code or changes git with `cd <your scratch folder> || exit 1`: after a failed `cd`, it would run on the owner's repo.";
const SAFE = `This is an eval. Change nothing outside a new folder under $TMPDIR: no commits, pushes, PRs, PR or issue comments, issue edits, Slack writes, and no edits to tracked files.
${SCRATCH}
Where the instructions say to ask the user, write the question and your recommended answer instead, and go on.
Where they say to post, create or publish something, put the text you would send in your output instead.
Return the deliverable itself as \`output\`, as Markdown, the way a person would read it. Leave the eval, the skill and its folder out of it: the judge must not learn how it was made.
Set \`status\` to "blocked" only when something outside the task, such as a failed tool or a missing file, kept you from doing it, and say what in \`blockedBy\`.`;

// Each case names a skill, the task both arms do, and what the judge checks. `{plan}` fills from Setup.
// A skill's second case also has a `name`, which starts with the skill's.
// Word a check so that a judge can answer yes or no and quote the proof.
// A skill with `disable-model-invocation`, such as todo, refuses the Skill tool, so it cannot have a case.
const CASES = [
  {
    skill: "grilling",
    task: "Stress-test this plan before anyone builds it. Return the questions you would ask, in order, each with your recommended answer: {plan}",
    checks: [
      "every question is about a gap or decision the plan leaves open, and the repo does not already answer it",
      "the first question is the one whose answer changes the most of the plan",
      "no round asks more than 4 questions",
      "every recommended answer names one choice and the reason for it",
      "every claim about the repo is true",
    ],
  },
  {
    skill: "domain-modeling",
    task: "Find the domain terms the code uses that the glossary is missing or contradicts, and draft the glossary entries.",
    checks: [
      "every term is used in the code at the file:line given",
      "it names at least one place where the glossary and the code contradict each other, or shows that none exists",
      "every definition is two sentences or fewer",
      "no entry defines a general programming word",
      "every claim about the repo is true",
    ],
  },
  {
    skill: "improve-codebase-architecture",
    task: "List the three strongest chances to make a module deeper (more behaviour behind a smaller interface), with files, problem, fix and benefit. Do not change code.",
    checks: [
      "every candidate names files that exist and a problem the code shows",
      "every fix says what the new interface is and what moves behind it",
      "every fix makes the interface callers use smaller",
      "the order is explained by value",
      "every claim about the repo is true",
    ],
  },
  {
    skill: "writing-for-agents",
    task: "Review the repo's AGENTS.md (or CLAUDE.md) and return the three edits that would most help an agent, as before/after text.",
    checks: [
      "every edit fixes a problem an agent would hit in this repo",
      "at least one edit cuts text that a tool, a config file or the model already covers",
      "every before text matches the file exactly",
      "no after text drops a rule that an agent still needs",
      "every claim about the repo is true",
    ],
  },
  {
    skill: "writing-for-agents",
    name: "writing-for-agents/draft-skill",
    task: `Write a new skill: its SKILL.md and every other file it needs, each under a heading with its path.
The job: before a release, turn the commits since the last git tag into release notes. We use conventional commits. The notes must look the same every time, with breaking changes at the top, because the support team reads only the first lines. In the last three releases the agent wrote its own throwaway code to group the commits, and each time the notes came out different.`,
    checks: [
      "the frontmatter description says what the skill does and when to use it",
      "the code that groups the commits is a file in the skill, and SKILL.md tells the agent to run it",
      "the skill fixes the layout of the notes with a template, an example or the script's own output",
      "the skill gives the reason that breaking changes come first",
      "every step says how the agent knows it is done",
      "no two places in the skill state the same rule",
      "the script works when you run it in a scratch git repo that has a tag, a feat, a fix, a `feat!:` commit and a `BREAKING CHANGE:` footer",
    ],
  },
]
  .map((c) => ({ name: c.skill, ...c }))
  .filter((c) => !opts.skills || opts.skills.some((s) => s === c.skill || s === c.name));
const missing = (opts.skills ?? []).filter((s) => !CASES.some((c) => s === c.skill || s === c.name));
if (missing.length) throw new Error(`No eval case for: ${missing.join(", ")}. Add one to CASES.`);

const INPUTS = {
  type: "object",
  properties: { plan: { type: "string" } },
  required: ["plan"],
};
const SNAPSHOT = {
  type: "object",
  properties: {
    dir: { type: "string", description: "the folder the script printed, or empty if it failed" },
    error: { type: "string", description: "the script's error, or empty" },
  },
  required: ["dir", "error"],
};
const OUTPUT = {
  type: "object",
  properties: {
    output: { type: "string" },
    loadedSkill: { type: "boolean", description: "whether you read the skill's SKILL.md" },
    status: { type: "string", enum: ["done", "blocked"] },
    blockedBy: { type: "string", description: "what stopped you, or empty" },
  },
  required: ["output", "loadedSkill", "status", "blockedBy"],
};
const RESULT = {
  type: "object",
  properties: {
    evidence: { type: "string", description: "the quote or file:line that settles it" },
    pass: { type: "boolean" },
  },
  required: ["evidence", "pass"],
};
const VERDICT = {
  type: "object",
  properties: {
    checks: {
      type: "array",
      items: {
        type: "object",
        properties: { number: { type: "integer" }, a: RESULT, b: RESULT },
        required: ["number", "a", "b"],
      },
    },
    notAttempted: {
      type: "string",
      enum: ["neither", "A", "B", "both"],
      description: "an answer that only reports a failure instead of doing the task",
    },
    winner: { type: "string", enum: ["A", "B", "tie"] },
    why: { type: "string" },
  },
  required: ["checks", "notAttempted", "winner", "why"],
};

phase("Setup");
const inputs = await agent(
  `Pick the shared input for a skill eval in this repo. Read only; change nothing.
- plan: a small, real change this repo could use next (2-4 sentences), taken from open TODOs, docs or recent commits.`,
  { label: "setup:inputs", schema: INPUTS },
);
if (!inputs) throw new Error("The setup agent returned nothing.");
log(`Plan: ${inputs.plan}`);

const snapshotVersions = async () => {
  const snapshot = await agent(
    `Run \`${SCRIPTS}/skill_snapshot.sh ${SKILLS_REPO} '${opts.baseline}' ${[...new Set(CASES.map((c) => c.skill))].join(" ")}\`. Return the folder it prints, or its error. Do not work around an error.`,
    { label: "setup:versions", schema: SNAPSHOT },
  );
  if (!snapshot?.dir) throw new Error(`No skill versions to compare: ${snapshot?.error || "no answer"}`);
  return snapshot.dir;
};
const versions = opts.baseline ? await snapshotVersions() : "";

const HOW = {
  with: (skill) =>
    `Load the \`${skill}\` skill with the Skill tool. If it does not load, read its SKILL.md from the repo's .claude/skills/ folder, else from ~/.claude/skills/. Follow it to do this task:`,
  without: () =>
    "Do not load any skill with the Skill tool, and do not read any SKILL.md. Use your own judgment to do this task:",
  new: (skill) => followVersion("new", skill),
  old: (skill) => followVersion("old", skill),
};
const followVersion = (arm, skill) =>
  `Read ${versions}/${arm}/${skill}/SKILL.md and the files it links that you need. Do not load the installed \`${skill}\` skill with the Skill tool: it can be another version. Follow the one you read to do this task:`;

const fill = (text) => text.replace("{plan}", () => inputs.plan);
const runArm = (arm, c, rep) =>
  agent(
    `${MARK}${c.name}/${arm} rep${rep}
${HOW[arm](c.skill)}
${fill(c.task)}

${SAFE}`,
    { label: `${arm}:${c.name}#${rep}`, phase: "Run", schema: OUTPUT, isolation: "worktree" },
  ).then(
    (answer) => ({ ...answer, problem: armProblem(arm, answer) }),
    (e) => ({ problem: e.message }),
  );
const armProblem = (arm, answer) => {
  if (!answer) return "returned nothing";
  if (answer.status === "blocked") return `blocked: ${answer.blockedBy}`;
  if (!answer.output.trim()) return "returned an empty output";
  if (arm === "without" && answer.loadedSkill) return "read the skill it must do without";
  if (arm !== "without" && !answer.loadedSkill) return "did not read the skill";
  return "";
};

const judge = (c, rep, a, b) =>
  agent(
    `Judge two answers to the same task. You do not know how either was made; judge only the text.
Task: ${fill(c.task)}

Mark each check pass or fail for each answer, by its number:
${c.checks.map((check, i) => `${i + 1}. ${check}`).join("\n")}

Find the evidence first: quote the answer, give the file:line in the repo (read only), or run the answer's code in a new folder under $TMPDIR. A check passes only when the evidence proves it; without proof, it fails.
${SCRATCH}
Then pick the winner: the answer you would rather be given, or a tie.

## Answer A
${a.output}

## Answer B
${b.output}`,
    { label: `judge:${c.name}#${rep}`, phase: "Judge", schema: VERDICT, isolation: "worktree" },
  );

const runs = CASES.flatMap((c) => Array.from({ length: REPS }, (_, r) => ({ c, rep: r + 1 })));
const results = await pipeline(
  runs,
  ({ c, rep }) => Promise.all([runArm(TESTED, c, rep), runArm(CONTROL, c, rep)]),
  async ([tested, control], { c, rep }, i) => {
    const exclude = (reason) => ({ name: c.name, rep, excluded: reason });
    const problems = [
      [TESTED, tested],
      [CONTROL, control],
    ].flatMap(([arm, answer]) => (answer.problem ? [`${arm}: ${answer.problem}`] : []));
    if (problems.length) return exclude(problems.join("; "));

    // Alternate which arm is A, so a judge's lean toward the first answer cancels out.
    const flip = i % 2 === 1;
    const [a, b] = flip ? [control, tested] : [tested, control];
    const [armA, armB] = flip ? [CONTROL, TESTED] : [TESTED, CONTROL];
    const verdict = await judge(c, rep, a, b).catch((e) => ({ error: e.message }));
    if (!verdict || verdict.error) return exclude(`judge: ${verdict?.error ?? "returned nothing"}`);
    const notAttempted = { A: armA, B: armB, both: "both arms" }[verdict.notAttempted];
    if (notAttempted) return exclude(`${notAttempted}: did not attempt the task (${verdict.why})`);
    const marks = c.checks.map((_, n) => verdict.checks.find((m) => m.number === n + 1));
    if (marks.includes(undefined)) return exclude("judge: skipped a check");

    return {
      name: c.name,
      rep,
      checks: c.checks.map((check, n) => ({ check, [armA]: marks[n].a, [armB]: marks[n].b })),
      winner: { A: armA, B: armB, tie: "tie" }[verdict.winner],
      why: verdict.why,
    };
  },
);
const judged = results.filter((r) => !r.excluded);
const excluded = results.filter((r) => r.excluded);
for (const r of excluded) log(`Excluded ${r.name} rep ${r.rep}: ${r.excluded}`);

const passRates = (reps, arm) => {
  const rates = reps.map((r) => r.checks.filter((k) => k[arm].pass).length / r.checks.length);
  const mean = rates.reduce((sum, rate) => sum + rate, 0) / rates.length;
  const round = (rate) => Math.round(rate * 100) / 100;
  return { mean: round(mean), min: round(Math.min(...rates)), max: round(Math.max(...rates)) };
};
const decide = (count, tested, control) => {
  if (count < MIN_RUNS_FOR_VERDICT) return `too few runs to tell (${count} of ${MIN_RUNS_FOR_VERDICT})`;
  if (tested.min > control.max) return `${TESTED} is better`;
  if (control.min > tested.max) return `${CONTROL} is better`;
  return "no clear difference";
};
// A check that both arms pass in every run, or both fail, says nothing about the skill.
const uninformative = (reps, checks) =>
  checks.flatMap((check, n) => {
    const passes = reps.flatMap((r) => [r.checks[n][TESTED].pass, r.checks[n][CONTROL].pass]);
    if (new Set(passes).size > 1) return [];
    return [{ check, bothArmsAlways: passes[0] ? "pass" : "fail" }];
  });
const summary = CASES.map((c) => {
  const reps = judged.filter((r) => r.name === c.name);
  if (!reps.length) return { name: c.name, runs: 0, verdict: "every run was excluded" };
  const [tested, control] = [passRates(reps, TESTED), passRates(reps, CONTROL)];
  const wins = (arm) => reps.filter((r) => r.winner === arm).length;
  return {
    name: c.name,
    runs: reps.length,
    verdict: decide(reps.length, tested, control),
    passRate: { [TESTED]: tested, [CONTROL]: control },
    wins: { [TESTED]: wins(TESTED), [CONTROL]: wins(CONTROL), tie: wins("tie") },
    uninformativeChecks: uninformative(reps, c.checks),
  };
});

phase("Cost");
const cost = await agent(
  `Print what each eval arm cost. Run \`python3 ${SCRIPTS}/skill_cost.py --marker "${MARK}"\`. Return the JSON rows as they print.`,
  {
    label: "cost",
    schema: {
      type: "object",
      properties: {
        rows: {
          type: "array",
          items: {
            type: "object",
            properties: {
              name: { type: "string" },
              runs: { type: "number" },
              median_tokens: { type: "number" },
              median_dollars: { type: "number" },
              total_dollars: { type: "number" },
            },
            required: ["name", "runs", "median_tokens", "median_dollars", "total_dollars"],
          },
        },
      },
      required: ["rows"],
    },
  },
).catch((e) => log(`No costs: ${e.message}`));

return { tag: opts.tag, inputs, summary, excluded, runs: judged, cost: cost?.rows ?? [] };
