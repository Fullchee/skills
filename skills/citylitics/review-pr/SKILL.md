---
name: review-pr
description: Review a PR, branch, local diff or files/dirs in two independent passes, bugs (a provider review skill, default the built-in /code-review) and code style ([code-style.md](code-style.md)). Fixes the bug and style findings, commits and pushes them, then prints the findings as two tables; never posts reviews or comments to GitHub. Use when asked to review a PR, a branch, local changes or specific files.
user-invocable: true
argument-hint: "[PR number | branch | local | <files/dirs>...] [--provider <skill> (default: code-review)] [--base <branch>]"
metadata:
  scope: repo
---

# Review PR

Two independent reviews of one target, **Bugs** and **Style**. Both are printed as two tables. Style rules live in [code-style.md](code-style.md) next to this file; never restate them here. Backend test conventions, including test file locations, are in [backend-test.md](backend-test.md); apply them to changed test files too and don't flag extra paths after the source prefix. Bug and style findings are both fixed, committed and pushed to the target's branch. Post nothing to GitHub beyond the push (no reviews, comments or replies).

## Steps

1. **Resolve the target.** Base: `--base`, else the PR's base, else `main`.
   - None: the current branch.
   - PR number, or a branch with an open PR: the PR (`gh pr view --json number,url,title,baseRefName,headRefOid`, `gh pr diff`).
   - Branch: `git diff <base>...<branch>`.
   - `local`: uncommitted changes (`git diff HEAD`, plus untracked files).
   - Files/dirs: the whole files, no diff.
   - Nothing to review: print `Nothing to review.` and stop.
2. **Resolve the provider.** `--provider`, else the built-in `code-review`; any installed review skill works (e.g. `mattpocock-skills:code-review`). An explicit provider that isn't installed: stop and say so. Default unavailable (e.g. Copilot): the Bugs pass reviews the target itself for correctness only (logic errors, edge cases, security, data loss, broken tests), with no style comments; that rule covers this pass only.
3. **Get ticket context.** Find the Jira ticket ID (pattern `[A-Z]+-[0-9]+`) in the branch name or PR title and fetch its summary and description. None found: continue without it.
4. **Run both passes in parallel**, each in its own sub-agent, each given the target, base, head SHA and ticket context.
   - **Bugs:** call the provider skill with step 1 target in a form it accepts and ticket context, and tell it to return findings only, not post them.
   - **Style:** check added and changed lines (files/dirs: every line) against [code-style.md](code-style.md). Each finding cites a rule ID and the exact line and says what's wrong at that line, why it matters and the fix.
     - Also flag every new use of `Any` (`typing.Any`, `Any` in annotations, casts to `Any`) on added or changed lines (files/dirs: every line), under the rule ID `no-new-any`. Fix it with the precise type (`TypedDict`, `Protocol`, a generic, `object` or a union). Existing `Any` on unchanged lines is not a finding. Ruff's `TID251` already bans `typing.Any` imports, so a finding here usually means a `# noqa` was added: flag that too.
     - Also flag every new `Optional[X]` on added or changed lines, under the rule ID `prefer-none-union`. Fix it with `X | None`, and drop the `Optional` import if it's now unused.
5. **Merge.** In diff modes, drop findings on unchanged lines. Report each problem once: a bug goes in Bugs even if a rule also covers it; provider findings about standards go in Style. One Style row per rule, listing every location.
6. **Fix bugs and style.** Apply every Bug and Style fix, on the target's branch:
   - Current branch, `local`, or files/dirs: edit in place.
   - Any other branch or PR: fix in a worktree of its head branch (`git worktree add`), so the current checkout stays untouched; remove the worktree afterwards.
   - Fix bugs first, then style, so each gets its own commit. Add or update a test for each bug fix when the repo has tests for that code.
   - A fix that needs a judgement call (unclear intent, a product decision, a large redesign, or a change to public behaviour beyond the bug): leave it, and mark the row `Not fixed: <reason>`, with the suggested code in Fix.
   - No findings: skip to step 8.
7. **Commit and push.** Make one commit for bug fixes (`fix(<scope>): apply review-pr bug fixes`, bug numbers in the body) and one for style fixes (`style(<scope>): apply review-pr style fixes`, rule IDs in the body), staging only the files you fixed (`git add <files>`) for each. Then `git push` (`-u origin <branch>` if it has no upstream). A failing hook: fix the cause and commit again. A rejected push (branch behind, or a fork you can't push to): keep the commits local and report it in the Bugs and Style headings; never force push. Done when the fix commits are on the remote branch or the reason it isn't is recorded.
8. **Update domain docs.** Only for targets with a diff (not files/dirs). Find the `CONTEXT.md` files that cover the changed code: the root one, or the per-context ones listed in `CONTEXT-MAP.md` (see `docs/agents/domain.md`). Check the diff against them, and fix any of these:
   - A new domain term the code uses that is missing from the glossary.
   - A renamed or redefined term whose entry is now wrong.
   - A glossary entry that contradicts the code, or a synonym the glossary says to avoid.
   - A change that contradicts an existing ADR in `docs/adr/`.

   Make the edits by following `/domain-modeling`. It names the files `GLOSSARY.md` and `GLOSSARY-MAP.md`; in this repo they are `CONTEXT.md` and `CONTEXT-MAP.md`, so use those names. Rules from it:
   - Edit only terms the diff touches. If a term's meaning is unclear from the code, list it in the `Domain docs:` line instead of guessing.
   - The file holds definitions only: no implementation details, specs or notes.
   - Write an ADR only when the change is hard to reverse, surprising without context and a real trade-off; otherwise skip it.
   - Create a file only when there is something to write.

   No `CONTEXT.md` and nothing to add, or the diff changes no domain language: skip. Commit with `docs(<scope>): update CONTEXT.md` and push the same way as step 7 (same worktree rules, no force push).
9. **Report.** Print the tables in the format below, so every bug and style issue found is shown, fixed or not. Post nothing beyond the push, even for a PR.

## Output format

Tables, raw Markdown:

````markdown
## Review: <#n title | branch | local | paths> vs <base> (provider: <skill>)
Ticket: <DEV-XXXX title | none>
Verdict: <Changes needed | Ready to merge>
Domain docs: <updated <file>, pushed in <short sha> | up to date | none found>

### Bugs (<count>, fixed in <short sha>, pushed to <branch> | not pushed: <reason>)
| # | Severity | What's wrong | Why it's wrong | How to reproduce | Fix |
|---|---|---|---|---|---|
| B1 | High | [app/x/services.py:42](<permalink>) Email sent inside `atomic()` | If the save rolls back, the email is already gone | Make `save()` raise after the send | Moved it after commit: `transaction.on_commit(lambda: send_welcome_email(user))` |

### Style (<count>, fixed in <short sha>, pushed to <branch> | not pushed: <reason>)
| # | Severity | What's wrong | Why it's wrong | Rule | Fix |
|---|---|---|---|---|---|
| S1 | Low | [app/x/views.py:88](<permalink>), [:120](<permalink>) Generic `try/except` around the view | It can swallow errors monitoring should see | `VIEW-5` | Removed it, kept only `report = build_report(request.user)` |
````

- Severity, by customer impact: `High` must be fixed before merge, `Medium` should be fixed, `Low` optional (e.g. tracking only).
- Verdict: `Changes needed` if any `Not fixed` Bug or Style row is `High`, else `Ready to merge`.
- Bugs: most severe first. Style: grouped by file.
- Important: Plain words, no jargon, no verbose explanations, simple language, No dashes "-" (outside code), Don't make the length too long. Assume the reader has no context.
- Links are permalinks pinned to the head SHA: `https://github.com/<owner>/<repo>/blob/<sha>/<path>#L<start>-L<end>`. Local or unpushed code: use `path:line`.
