---
name: explain-change
description: Answer a question about changed lines and post the answer as an inline comment on this branch's PR.
disable-model-invocation: true
argument-hint: "[@file#Lstart:end link] [question (default: why is this change needed?)]"
---

# Explain a change on the PR

Answer a reviewer-style question about a range of changed lines. Then post the answer on github.com as an inline comment on those lines, so reviewers see the *why* beside the code.

## Steps

1. **Parse the arguments.**
   - The link looks like `[@index.tsx#L30:31](file:///abs/path/index.tsx#L30:31)`. Take the absolute path from the `file://` URL. Take `START` and `END` from `#L<start>:<end>`. `#L30` alone means `START = END = 30`.
   - The rest is the question. No question: use "Why is this change needed?".
   - No link: ask for one and stop.

2. **Find the PR.** From the file's repo:

   ```bash
   gh pr view --json number,url,headRefName,headRefOid,baseRefName   # → NUMBER, HEAD_SHA, BASE
   gh repo view --json nameWithOwner -q .nameWithOwner                # → OWNER/REPO
   ```

   No PR for this branch: tell the user and stop.

3. **Answer the question.** Read the lines, their diff against the base (`git diff origin/$BASE...HEAD -- <file>` plus `git diff HEAD -- <file>`), and the code they touch. Verify each claim: run the type checker, test or grep that settles it. Mark any claim you could not check as unverified. Done when every sentence of the answer is checked or marked.

4. **Get the lines onto the PR head.** GitHub accepts an inline comment only on a line in the PR diff at `HEAD_SHA`.
   - The lines have uncommitted changes: commit and push them per [push-fixes](../push-fixes/SKILL.md), with a conventional commit for that change only. Commit only the file of the link. Then re-read `HEAD_SHA` with `gh pr view`.
   - The lines are not in the PR diff (unchanged code): post a plain PR comment in step 5 instead, with `path:START-END` at the top.

   Done when the working-tree lines `START`–`END` match the lines at `HEAD_SHA`, so the local line numbers are valid on the PR.

5. **Post the comment.** Write it for a reviewer who did not see the question: lead with the reason, use short bullets or two to four sentences, and wrap code in backticks. Leave out the question and leave out "you asked".

   ```bash
   gh api repos/$OWNER/$REPO/pulls/$NUMBER/comments \
     -f commit_id="$HEAD_SHA" -f path="<repo-relative path>" -f side=RIGHT \
     -F line=$END [-F start_line=$START -f start_side=RIGHT] \
     -f body="$BODY" --jq .html_url
   ```

   Pass `start_line` only when `START < END`. Fallback for unchanged lines: `gh pr comment $NUMBER --body "$BODY"`.

6. **Report.** Give the answer and the comment URL. Name any commit you pushed in step 4.

## Next

End the reply with one recommended next step. Infer it from what just happened and the skills available (name it as a slash command), or say "Done".
