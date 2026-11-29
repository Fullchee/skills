---
name: review-pr
description: "Review a PR, branch, local diff or files in parallel passes (bugs, path-scoped style rules, cross-file rules, and the Jira spec), verify each finding, fix and push the real ones, post one summary comment, and print fixed, unfixed and dismissed findings as tables. Use when asked to review a PR, a branch, local changes or specific files."
user-invocable: true
argument-hint: "[PR number | PR comment URL | branch | local | <files/dirs>...] [--provider <skill> (default: code-review)] [--base <branch>]"
metadata:
  scope: repo
---

# Review PR

Independent reviews of one target, **Bugs**, **Style**, **Cross-file** and (with a ticket) **Spec**. Fixed findings are printed as two tables; unfixed ones go in a separate third table and dismissed ones in a fourth. Style rules live next to this file; never restate them here. [rules/](rules/) holds the generic rules (my personal preferences), one file per language or tool, each scoped by its `paths` frontmatter. [repos/](repos/) holds one folder per repo (`repos/<repo-name>/`, e.g. [repos/watrhub-django/](repos/watrhub-django/)) with rules that apply only to that repo. [cross-file.md](cross-file.md) holds the rules that need every changed file at once. Bug and style findings are both fixed, committed and pushed to the target's branch. Post nothing to GitHub beyond the push, the comments in steps 11 and 12 (the summary comment, and the quote reply only when a comment URL was given) and the gate in [pr-gate.md](pr-gate.md). No reviews or inline comments.

When `<owner>`, the part of the repo before `/`, is a personal `gh` account other than the active one (e.g. `Fullchee`), run every `gh` call and helper with `GH_TOKEN=$(gh auth token --user <owner>)`.

### PR ownership

For a `pr` target, `pr-gate` (step 1) prints `mine`: the `gh` account running the review wrote the PR. Steps that differ point here.

| | `mine` | not `mine` |
|---|---|---|
| **Fixes** (steps 8 to 10) | Fix, commit and push | Never commit or push. Every kept Bug and Style row goes in Not fixed with `⚠️ Not fixed: not your PR` and the fix as Suggested fix |
| **Comment** (step 11) | Fix counts and fix commit SHAs | One sentence with counts by severity, then the Not fixed and Dismissed tables inside `<details><summary>Findings</summary>` … `</details>` |
| **Gate** ([pr-gate.md](pr-gate.md)) | Status and draft/ready flip | None |

## Steps

1. **Resolve the target.** Run `$SKILL_DIR/scripts/review_helpers.py target <args>` (`$SKILL_DIR` is this skill's base directory; `--help` lists every subcommand). It prints JSON with `kind` (`current`, `branch`, `pr`, `local`, `paths`, or `unknown` with exit 1) and, for `pr`, the number, repo, URL and `source_comment`, following the rules below. Base: `--base`, else the PR's base, else `main`.
   - None: the current branch, or its open PR.
   - PR number, or a branch with an open PR: the PR (`gh pr view --json number,url,title,baseRefName,headRefOid`, `gh pr diff`).
   - Branch: `git diff <base>...<branch>`.
   - `local`: uncommitted changes (`git diff HEAD`, plus untracked files).
   - Files/dirs: the whole files, no diff.
   - PR comment URL (`https://github.com/<owner>/<repo>/pull/<n>#issuecomment-<id>`, `#discussion_r<id>` or `#pullrequestreview-<id>`): the PR `<n>`. The script fetches the comment with `gh api` and returns its author, body and URL as `source_comment`, the **source comment**. It is `null` when the fetch fails or the comment belongs to another PR: review the PR without a source comment.
   - Nothing to review: print `Nothing to review.` and stop.

   For a `pr` target, also run `$SKILL_DIR/scripts/review_helpers.py pr-gate <number> [--repo <repo>]`. It prints `mine` (see [PR ownership](#pr-ownership)), `personal` (`<owner>` is the account running the review), `draft`, `head`, `branch` and the head's `agent-review` `status`. When `mine`, do [pr-gate.md](pr-gate.md) Start now.
2. **Resolve the provider.** `--provider`, else the built-in `code-review`; any installed review skill works (e.g. `mattpocock-skills:code-review`). An explicit provider that isn't installed: stop and say so. Default unavailable (e.g. Copilot): the Bugs pass reviews the target itself for correctness only (logic errors, edge cases, security, data loss, broken tests), with no style comments; that rule covers this pass only.
3. **Get history.** For a `pr` target, run `$SKILL_DIR/scripts/review_helpers.py ledger show <repo> <number>`: the PR's past findings with their status (`fixed`, `not-fixed`, `dismissed`), kept outside the repo. When roborev is installed and the branch exists locally, also read `roborev job list --branch <branch> --json` and `roborev job show --job <id>` for its open reviews. Pass both to every pass in step 5.
4. **Get ticket context.** Find the Jira ticket ID with `$SKILL_DIR/scripts/review_helpers.py ticket <branch> "<PR title>"` (prints the ID or an empty line) and fetch its summary and description. None found: continue without it.
5. **Run the passes in parallel**, each in its own sub-agent, each given the target, base, head SHA, ticket context and step 3's history. A PR is always reviewed whole (`<base>...<head>`), never just the newest commits: each commit can be fine while the result is a mess. With history, tell each pass:
   - Skip a finding the ledger marks `dismissed` unless the code at that spot changed since.
   - Report a ledger `fixed` finding that is back as a regression.
   - Report a roborev finding the code still has, marked `(also in roborev)`.
   - **Bugs:** call the provider skill with step 1 target in a form it accepts and ticket context, and tell it to return findings only, not post them. Also tell it to:
     - Look past the diff, where grep stops: callers, API response shapes, DB columns, feature flags and code a few calls downstream.
     - Ask whether each change fixes the cause or hides a symptom: a guard that masks a broken invariant, a retry that hides a broken contract.
     - Ask what happens if an operation runs twice, or a previous run crashed halfway.
     - Name the one fact the change's safety depends on, and prove it with a small script or test that runs the real code. If it can't, mark it unproven.
     - Judge the change as a whole: code repeated across commits, leftovers from an approach a later commit abandoned, and a simpler design that does the same job.
   - **Spec:** only with ticket context. Compare the diff with the ticket and report requirements that are missing or partly done, behaviour nobody asked for, and requirements built wrong. Quote the ticket line for each finding.
   - **Style:** pipe the changed file paths (files/dirs: the given files), one per line, to `$SKILL_DIR/scripts/route-rules.py --repo <repo-name>` (`gh repo view --json nameWithOwner`, else the `origin` remote; the part after `/`). It prints JSON buckets (`backend`, `frontend`, `general`, or joined like `backend+frontend`), each with its files and the rule files that apply to each file. Run one Style sub-agent per bucket (`subagent_type: code-reviewer`, read-only; if it is not installed, use the default), given only that bucket's files, their diff and its rule files, so each reads only its own domain. Each checks added and changed lines (files/dirs: every line) against the rules that apply to that file. Repo rules win when they conflict with a generic rule. Skip anything a linter or formatter in the repo already enforces. Each finding gives the exact line and says what's wrong at that line, why it matters and the fix.
   - **Cross-file:** check the whole target against [cross-file.md](cross-file.md). No Style sub-agent checks these rules: each sees only its own bucket.
6. **Merge.** In diff modes, drop findings on unchanged lines: write the findings as a JSON list of `{"file", "line", ...}` and run `$SKILL_DIR/scripts/review_helpers.py changed-lines --findings <file> --base <base> --head <head>` (or `--diff <file>` for a saved diff, e.g. `gh pr diff`). It prints the kept findings; one with no `line` is kept. Report each problem once: a bug goes in Bugs even if a rule also covers it; provider findings about standards go in Style. Cross-file findings go in Style, except the rules marked "never fix", which go in Not fixed. Spec findings go in Bugs with Type `Spec`, except behaviour nobody asked for, which goes in Not fixed: removing it is a product decision. One Style row per problem, listing every location.
7. **Verify findings.** Every kept finding becomes a commit, so check each one against the code first. Dismiss a finding when:
   - It describes a failure no caller can reach. Trace the call sites; keep it only when a real path leads there.
   - It is a preference ("I would do it differently") with no concrete problem.
   - It flags a pattern the rest of the codebase uses consistently.
   - It is a nit dressed up as a bigger problem.

   Keep security and data loss findings unless you show the path is unreachable. Put each dismissed finding in the Dismissed table with the reason. Done when every finding is kept or dismissed.
8. **Fix bugs and style.** Not `mine`: follow [PR ownership](#pr-ownership) and skip to step 11. Otherwise apply every Bug and Style fix, on the target's branch, following step 1 of [push-fixes](../push-fixes/SKILL.md). For `local` and files/dirs, the uncommitted changes are the target: edit in place without stopping.
   - Fix bugs first, then style, so each gets its own commit. Add or update a test for each bug fix when the repo has tests for that code. Keep test code minimal: add a case to an existing parametrized test before writing a new test, and never duplicate an existing test.
   - A fix that needs a judgement call (unclear intent, a product decision, a large redesign, or a change to public behaviour beyond the bug): leave it, and put it in the Not fixed table with `⚠️ Not fixed: <reason>` and the suggested code in Fix.
   - No findings: skip to step 10.
9. **Commit and push.** Make one commit for bug fixes (`fix(<scope>): apply review-pr bug fixes`, bug numbers in the body) and one for style fixes (`style(<scope>): apply review-pr style fixes`, the fixed problems in the body), staging only the files you fixed (`git add <files>`) for each. Then commit and push as [push-fixes](../push-fixes/SKILL.md) steps 2–4 say. Report a failed push in the Bugs and Style headings. Done when the fix commits are on the remote branch or the reason it isn't is recorded.
10. **Update domain docs.** Only for targets with a diff (not files/dirs), and never on a PR that is not `mine`. Find the `CONTEXT.md` files that cover the changed code: the root one, or the per-context ones listed in `CONTEXT-MAP.md` (see `docs/agents/domain.md`). Check the diff against them, and fix any of these:
   - A new domain term the code uses that is missing from the glossary.
   - A renamed or redefined term whose entry is now wrong.
   - A glossary entry that contradicts the code, or a synonym the glossary says to avoid.
   - A change that contradicts an existing ADR in `docs/adr/`.

   Make the edits by following `/domain-modeling`. It names the files `GLOSSARY.md` and `GLOSSARY-MAP.md`; in this repo they are `CONTEXT.md` and `CONTEXT-MAP.md`, so use those names. Rules from it:
   - Edit only terms the diff touches. If a term's meaning is unclear from the code, list it in the `Domain docs:` line instead of guessing.
   - The file holds definitions only: no implementation details, specs or notes.
   - Write an ADR only when the change is hard to reverse, surprising without context and a real trade-off; otherwise skip it.
   - Create a file only when there is something to write.

   No `CONTEXT.md` and nothing to add, or the diff changes no domain language: skip. Commit with `docs(<scope>): update CONTEXT.md` and push the same way as step 9 (same worktree rules, no force push).
11. **Comment on the PR.** Only when the target is a PR. Write the comment to a file and post it after the push with `$SKILL_DIR/scripts/review_helpers.py upsert-comment <repo> <number> --body-file <file>`. It edits this skill's earlier comment on the PR, or adds one, and prints its URL. In plain words:
   - Start with `**ELI5:**` and what the whole PR does, explained like I am five (as `/eli5-diff` would): at most 3 short sentences, no jargon, no file names, for a reader with no context. Describe the PR as it stands after your fixes, not this review.
   - Say that you ran `/review-pr` on this PR, with the verdict.
   - Then the part [PR ownership](#pr-ownership) gives. For `mine`: say how many findings you did not fix and why, if any. Never claim "all fixed" when the Not fixed table has rows. Commits not pushed: say so and skip the "fixed" claim.
   - End with `Reviewed at <short sha>`: the head after your fixes, or the reviewed head when you pushed nothing.
12. **Quote reply.** Only when there is a valid source comment. Post one short comment with `gh pr comment <number> --body-file <file>`, even when no fixes were made:
    - Start with the source comment quoted: `> @<author> <body>` (every line prefixed with `> `, trimmed to about 5 lines), then the source URL.
    - Below it, reply in 1 to 3 plain sentences: what the review found about that comment's point, and the fix commit SHA if one covers it. Say plainly if the comment is not a problem, with the reason.
    - Do not repeat the summary comment or the tables.
13. **Record and gate.** Only for a `pr` target.
    - Record every finding with `$SKILL_DIR/scripts/review_helpers.py ledger record <repo> <number> --head <sha> --findings <file>`, where `<sha>` is the full SHA behind step 11's `Reviewed at` and each finding is `{"file", "line", "type", "summary", "severity", "status"}`. Status is `fixed`, `not-fixed` or `dismissed`.
    - `mine`: do [pr-gate.md](pr-gate.md) Finish.
14. **Report.** Print the tables in the format below, so every bug and style issue found is shown. Fixed rows go in Bugs and Style, unfixed rows only in Not fixed, dismissed rows only in Dismissed. Post nothing else, even for a PR.

## Output format

Tables, raw Markdown:

````markdown
## Review: <#n title | branch | local | paths> vs <base> (provider: <skill>)
Ticket: <DEV-XXXX title | none>
Verdict: <Changes needed | Ready to merge>
Domain docs: <updated <file>, pushed in <short sha> | up to date | none found>

### Bugs (<count>, fixed in <short sha>, pushed to <branch> | not pushed: <reason>)
| # | Severity | Type | What's wrong | Why it's wrong | How to reproduce | Fix | File |
|---|---|---|---|---|---|---|---|
| B1 | High | Data integrity | Email sent inside `atomic()` | If the save rolls back, the email is already gone | Make `save()` raise after the send | Moved it after commit: `transaction.on_commit(lambda: send_welcome_email(user))` | [app/x/services.py:42](zed://file/Users/me/repo/app/x/services.py:42) |

### Style (<count>, fixed in <short sha>, pushed to <branch> | not pushed: <reason>)
| # | Severity | Type | What's wrong | Why it's wrong | Fix | File |
|---|---|---|---|---|---|---|
| S1 | Low | Error handling | Generic `try/except` around the view | It can swallow errors monitoring should see | Removed it, kept only `report = build_report(request.user)` | [app/x/views.py:88](zed://file/Users/me/repo/app/x/views.py:88), [app/x/views.py:120](zed://file/Users/me/repo/app/x/views.py:120) |

### ⚠️ Not fixed (<count>)
| # | Severity | Type | What's wrong | Why it's wrong | Reason not fixed | Suggested fix | File |
|---|---|---|---|---|---|---|---|
| B2 | High | Product decision | Report totals ignore archived items | Customers may see wrong numbers | Unclear if archived items should count | `Item.objects.filter(archived=False)` | [app/x/reports.py:30](zed://file/Users/me/repo/app/x/reports.py:30) |

### Dismissed (<count>)
| # | Type | Finding | Reason dismissed | File |
|---|---|---|---|---|
| B3 | Null handling | `user` may be `None` | Both callers pass a logged in user | [app/x/services.py:12](zed://file/Users/me/repo/app/x/services.py:12) |
````

- Severity, by customer impact: `High` must be fixed before merge, `Medium` should be fixed, `Low` optional (e.g. tracking only).
- Verdict: `Changes needed` if any Not fixed row is `High`, else `Ready to merge`. Get it from `$SKILL_DIR/scripts/review_helpers.py verdict --rows <file>`, given the Not fixed rows as JSON (`[{"severity": "High"}, ...]`).
- Bugs and Style hold only fixed rows. Never put an unfixed row there. Start each Fix with `Fixed:`.
- Not fixed: one table for both kinds, bugs first, keeping the B/S numbers. Start Reason not fixed with `⚠️ Not fixed:` (keep the emoji). Omit the table when everything was fixed.
- Dismissed: one table for both kinds, keeping the B/S numbers. Omit it when nothing was dismissed.
- Counts in the Bugs and Style headings are fixed rows only. A kind with no fixed rows: omit its table.
- Bugs: most severe first. Style: grouped by file.
- Important: Plain words, no jargon, no verbose explanations, simple language, No dashes "-" (outside code), Don't make the length too long. Assume the reader has no context.
- Type: a short category for the problem (e.g. `Data integrity`, `Error handling`, `Naming`). The What's wrong column holds only the problem, with no path.
- File is the right-most column. Make each location a clickable link with `$SKILL_DIR/scripts/review_helpers.py link <path> <line>`, run inside the target repo, where `<path>` is from the repo root. It prints `[path:line](zed://file/<abs repo root>/<path>:<line>)`. One link per location, separated by `, `, each with the full path. No GitHub permalinks.
