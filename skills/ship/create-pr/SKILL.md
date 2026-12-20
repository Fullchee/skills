---
name: create-pr
description: "Open or update a GitHub PR from the branch: write the repo's PR template sections (title, summary, sketch, evidence, review steps, quiz), then push and open it with a script. Use when asked to open, create or update a PR, or to rewrite a stale PR body."
user-invocable: true
argument-hint: "[draft] [update] [base-branch]"
---

# Create PR from Branch

Write the prose for the repo's PR template, then let `pr_body.py` open or update the PR. The script owns the `Closes #N` line, the title length, template lookup, push, GitHub calls and image upload.

`$SKILL_DIR` is this skill's base directory. If the repo has its own `.claude/skills/create-pr/SKILL.md`, follow that one instead: it knows that repo's template and scripts.

## Repo facts

Read these in the target repo first. A missing file means its default.

- **Template**: `PULL_REQUEST_TEMPLATE.md` in `.github/`, the root or `docs/`. Default: `$SKILL_DIR/references/default-template.md`. Each comment in it says what goes in its section.
- **PR facts**: `docs/agents/pull-requests.md`, then the PR rules in `AGENTS.md` or `CLAUDE.md`. They name the raw material, title rules, and how to take screenshots and recordings. Default: use the commits and any plan file the diff adds, a conventional commit title, and no screenshots.
- **Review facts**: `docs/agents/review.md`, for where API shapes live (the sketch) and the evidence that needs a person. Default: no fixed API folder. The Evidence step lists the default person-only steps.
- **Words**: the repo's `GLOSSARY.md` or `CONTEXT.md`. Without one, use the words the code uses.

## Steps

1. **Diff** `origin/<base>...HEAD`. The base is the word in `$ARGUMENTS` that is not `draft` or `update`. Without one, the script uses the open PR's base, else the repo's default branch (`gh repo view --json defaultBranchRef`).
2. **Find the issue.** Take the number from the branch name (`123-slug` or `#123`), else from a `Closes #N` line in the open PR's body. Read it with `gh api repos/<repo>/issues/<n>`. The repo is `gh repo view --json nameWithOwner`. Without an issue, use the diff and commits only.
3. **Gather raw material** as the PR facts say: the issue, the title, summary bullets, review steps and a source plan line. Write the title as a conventional commit subject. The script refuses a title of more than 66 characters.
4. **Write each section** as the comment above its placeholder in the template says. Write in ASD-STE100 Simplified Technical English. Use the repo's glossary terms. Apply it to the title and all prose, never to code, commands, names or quoted text:
   - **Length:** at most 20 words in an instruction, 25 in a description.
   - **Grammar:** active voice, simple tenses, no contractions. One instruction per sentence. Only the modals can, will and must.
   - **Words:** one word per meaning across the body. Noun chains of three words at most.

   The sections also need these steps:

   - **Sketch:** a Before and an After flowchart, as the template says. Mark the boxes that change with the `removed` and `added` classes and `− ` or `+ ` prefixes. The script refuses a Mermaid pair that gives no box a class. Show a changed API shape as a `diff` block.
   - **Evidence:** get proof for each claim in the summary. Do not stop at "no evidence" while an agent can still get it. Try these, best first:
     1. **Annotated screenshots** of a visual change, taken as the PR facts say. If the app or Storybook is not running, start it. The script uploads and sizes them. Never link a bare screenshot. For motion (animations, transitions), record a video.
     2. **Execution:** run the changed path and show its output, such as a script or a command that CI does not run. Or show a test that fails on the base and passes on the head: check out the base in a temporary worktree to run it.
     3. **Needs a person:** use this only if every way to prove a claim needs a step in the review facts' "Evidence that needs a person" list. The default list:
        - a physical device
        - a real account sign-in or a browser login
        - a paid or quota-limited build
        - a write to a shared system that is not part of the change

        A slow step, or a step that needs a setup command, is not in that list.

     To prove a claim, evidence must run on this branch's head and show the claimed behaviour. Proof that the code ran is not enough.

   - **Review Instructions:** end with the source plan line. If Step 3 finds no plan, end with that warning.

5. **Write `pr.json`** in a temp folder.
   - **Template with `{AI …}` placeholders:** a key for each section: `title`, `summary`, `sketchBefore`, `sketchAfter`, `evidence`, `review` and `quiz`. A key you leave out keeps its placeholder.
   - **Template without placeholders:** `title` and `body`, the whole body written under the template's headings as its comments say.

   Put local image paths in the prose as `![<alt>](/abs/path.png)`: the script uploads them.
6. **Run** `$SKILL_DIR/scripts/pr_body.py <pr.json> [--base <base>] [--draft] [--issue <n>]` from the repo root. Pass `--issue` for an issue that the branch name does not hold. It pushes the branch and creates the PR, or rewrites the open one. For an issue that `gh api` finds, it adds `Closes #N` to the body. It prints the PR number and URL. On an error, fix what it names and run it again.

**Update** (`update`, or the PR exists): run the same command. A rewrite keeps a `## Merge Risk` section that a reviewer wrote, and nothing else. Read the open PR's body first, and copy its uploaded `<img>` tags and video URLs into the evidence, unless new screenshots or videos replace them.

**Draft** (user says "draft"): skip Step 4. Write only `title` and pass `--draft`.

If the repo's rules say to push straight to the default branch and skip PRs, stop and say so instead.

If the repo's rules ask for a review, have a subagent run `review-pr` on the PR after your last push. Do not run it from this skill, because it pushes fixes after the body is written.

## Output format

Print the PR number and URL that the script prints.
