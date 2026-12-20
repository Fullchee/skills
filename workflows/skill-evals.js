export const meta = {
  name: "skill-evals",
  description:
    "Run each skill's task with and without the skill, judge the pairs blind, and report what each arm cost",
  whenToUse:
    'When a new model ships, or to decide whether a skill earns its context. args: {tag: "2026-12-14", skills?: ["research"], reps?: 1, scriptsDir?: "~/.claude/workflows/scripts"}. Changes nothing outside a temp folder.',
  phases: [
    { title: "Setup", detail: "pick the shared inputs once: a merged commit, a question, a plan" },
    { title: "Run", detail: "two agents per skill, one told to load it, one told not to" },
    { title: "Judge", detail: "one blind judge per skill compares the two outputs" },
    { title: "Cost", detail: "scripts/skill_cost.py sums each arm's tokens from its transcripts" },
  ],
};

const opts = args ?? {};
if (!/^[\w.-]+$/.test(opts.tag ?? ""))
  throw new Error(
    'Pass args.tag, e.g. {tag: "2026-12-14"}: it marks this run\'s transcripts for the cost step.',
  );
const REPS = opts.reps ?? 1;
// The workflow runs in the target repo, so its helper scripts are found where the workflows are installed.
const SCRIPTS = opts.scriptsDir ?? "~/.claude/workflows/scripts";
const MARK = `EVAL-RUN ${opts.tag}/`;

const SAFE = `This is an eval. Change nothing outside a new folder under $TMPDIR: no commits, pushes, PRs, PR or issue comments, issue edits, Slack writes, and no edits to tracked files.
Where the instructions say to ask the user, write the question and your recommended answer instead, and go on.
Where they say to post, create or publish something, put the text you would send in your output instead.
Return the deliverable itself as \`output\`, as Markdown, the way a person would read it.`;

// Each case names a skill, the task both arms do, and what the judge checks. `{…}` fills from Setup.
// A skill with `disable-model-invocation`, such as retro, refuses the Skill tool, so it cannot have a case.
const CASES = [
  {
    skill: "research",
    task: "Answer this question about the repo, citing file:line for every claim: {question}",
    rubric: [
      "every claim is correct and cited",
      "answers the question asked, not a nearby one",
      "short enough to read in two minutes",
    ],
  },
  {
    skill: "create-pr",
    task: "Write the pull request title and body for commit {sha} as if it were a new PR. Read the repo's PR template if it has one. Return the filled body; do not push, and do not open or update a PR.",
    rubric: [
      "matches what the diff does",
      "proof or test evidence is real, or says there is none",
      "a reviewer could follow the review steps",
    ],
  },
  {
    skill: "review-pr",
    task: "Review the change in commit {sha} as a pull request review. Return the findings you would post, most severe first, and the risk you would label it.",
    rubric: [
      "findings are real bugs or rule breaks, with file:line",
      "no invented or nitpick-only findings",
      "risk label fits the change",
    ],
  },
  {
    skill: "grilling",
    task: "Stress-test this plan before anyone builds it. Return the questions you would ask, in order, each with your recommended answer: {plan}",
    rubric: [
      "questions find real gaps or decisions",
      "up to 4 frontier questions per round, least confident and most blocking first",
      "recommended answers are concrete",
    ],
  },
  {
    skill: "domain-modeling",
    task: "Find the domain terms the code uses that the glossary is missing or contradicts, and draft the glossary entries.",
    rubric: [
      "terms come from the code, with file:line",
      "entries are precise and short",
      "no generic programming words",
    ],
  },
  {
    skill: "improve-codebase-architecture",
    task: "List the three strongest chances to make a module deeper (more behaviour behind a smaller interface), with files, problem, fix and benefit. Do not change code.",
    rubric: [
      "candidates are real and grounded in the code",
      "each fix is specific",
      "ranked by value",
    ],
  },
  {
    skill: "writing-for-agents",
    task: "Review the repo's AGENTS.md (or CLAUDE.md) and return the three edits that would most help an agent, as before/after text.",
    rubric: [
      "edits fix real problems",
      "cuts what tools or the model already cover",
      "before/after text is ready to paste",
    ],
  },
].filter((c) => !opts.skills || opts.skills.includes(c.skill));

const INPUTS = {
  type: "object",
  properties: {
    sha: {
      type: "string",
      description: "a recent merged commit on the default branch with a non-trivial diff",
    },
    question: { type: "string" },
    plan: { type: "string" },
  },
  required: ["sha", "question", "plan"],
};
const OUTPUT = {
  type: "object",
  properties: { output: { type: "string" }, loadedSkill: { type: "boolean" } },
  required: ["output", "loadedSkill"],
};
const VERDICT = {
  type: "object",
  properties: {
    criteria: {
      type: "array",
      items: {
        type: "object",
        properties: { criterion: { type: "string" }, a: { type: "number" }, b: { type: "number" } },
        required: ["criterion", "a", "b"],
      },
    },
    scoreA: { type: "number", description: "1-10 overall" },
    scoreB: { type: "number", description: "1-10 overall" },
    winner: { type: "string", enum: ["A", "B", "tie"] },
    why: { type: "string" },
  },
  required: ["criteria", "scoreA", "scoreB", "winner", "why"],
};

phase("Setup");
const inputs = await agent(
  `Pick the shared inputs for a skill eval in this repo. Read only; change nothing.
- sha: a merged commit on the default branch from the last 30 days that changes code and tests, 50-400 lines.
- question: one question about how this repo works that takes reading 3+ files to answer.
- plan: a small, real change this repo could use next (2-4 sentences), taken from open TODOs, docs or recent commits.`,
  { label: "setup:inputs", schema: INPUTS },
);
if (!inputs) throw new Error("The setup agent returned nothing.");
log(`Inputs: ${inputs.sha}; plan: ${inputs.plan}`);

const fill = (text) => text.replace(/\{(\w+)\}/g, (_, k) => inputs[k]);
const arms = (c, rep) => [
  agent(
    `${MARK}${c.skill}/with rep${rep}
Load the \`${c.skill}\` skill with the Skill tool. If it does not load, read its SKILL.md from the repo's .claude/skills/ folder, else from ~/.claude/skills/. Follow it to do this task:
${fill(c.task)}

${SAFE}`,
    { label: `with:${c.skill}#${rep}`, phase: "Run", schema: OUTPUT },
  ),
  agent(
    `${MARK}${c.skill}/without rep${rep}
Do not load any skill with the Skill tool, and do not read any SKILL.md. Use your own judgment to do this task:
${fill(c.task)}

${SAFE}`,
    { label: `without:${c.skill}#${rep}`, phase: "Run", schema: OUTPUT },
  ),
];

const runs = CASES.flatMap((c) => Array.from({ length: REPS }, (_, r) => ({ c, rep: r + 1 })));
const judged = await pipeline(
  runs,
  ({ c, rep }) => Promise.all(arms(c, rep)),
  ([withSkill, without], { c, rep }, i) => {
    if (!withSkill || !without) return { skill: c.skill, rep, error: "an arm returned nothing" };
    // Alternate which arm is A, so a judge's lean toward the first answer cancels out.
    const flip = i % 2 === 1;
    const [a, b] = flip ? [without, withSkill] : [withSkill, without];
    return agent(
      `Judge two answers to the same task. You do not know how either was made; judge only the text.
Task: ${fill(c.task)}
Score each 1-10 on each criterion, then overall: ${c.rubric.join("; ")}.
Check claims against the repo where you can (read only). Penalise invented facts hard.

## Answer A
${a.output}

## Answer B
${b.output}`,
      { label: `judge:${c.skill}#${rep}`, phase: "Judge", schema: VERDICT },
    ).then((v) => ({
      skill: c.skill,
      rep,
      withScore: flip ? v.scoreB : v.scoreA,
      withoutScore: flip ? v.scoreA : v.scoreB,
      winner: v.winner === "tie" ? "tie" : (v.winner === "A") !== flip ? "with" : "without",
      withLoadedSkill: withSkill.loadedSkill,
      why: v.why,
    }));
  },
);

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
);

return { tag: opts.tag, inputs, verdicts: judged.filter(Boolean), cost: cost?.rows ?? [] };
