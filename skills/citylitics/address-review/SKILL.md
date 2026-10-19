---
name: address-review
description: Given a GitHub PR or PR review link (e.g. https://github.com/org/repo/pull/123#pullrequestreview-456), go through each review comment, judge whether it is valid, fix the valid ones, commit and push, reply, and resolve the threads. Use when the user pastes a PR/review URL and asks to address, handle, or work through its comments.
user-invocable: true
argument-hint: "<github PR or review url>"
---

# Address a PR review

Work through every comment of one review (or of the whole PR, if the link has no review fragment): decide if it is valid, fix it, push, reply, resolve.

Unlike `/address-pr-comments`, which works on the current branch's PR, this takes a link, so it can target any PR and any single review.

Skip a thread whose comments all start with `[no-bot]` (meant for a human) or `🤖` (a reply this skill posted earlier; replies go out under the user's login, so the marker is the only way to tell).

## Steps

### 1. Parse the link

`https://github.com/OWNER/REPO/pull/NUMBER[#pullrequestreview-REVIEW_ID]`

Also accept `#discussion_rNNN` (one comment) and no fragment (every unresolved thread). Anything else: say what you need and stop.

### 2. Get onto the PR's branch

```bash
gh pr view $NUMBER -R $OWNER/$REPO --json headRefName,headRepositoryOwner,isCrossRepository,state
```

- Closed or merged: tell the user and stop.
- Already on `headRefName` in the right repo: work in place. Uncommitted changes there: stop and ask, never stash or discard.
- Otherwise: `gh pr checkout $NUMBER -R $OWNER/$REPO` in a worktree (`git worktree add`) so the current checkout stays untouched. Remove the worktree at the end.
- `isCrossRepository` and you can't push to the fork: still triage and reply, but keep fixes local and say so.

### 3. Fetch the threads

For a `pullrequestreview-` link, first get the review's comment IDs:

```bash
gh api repos/$OWNER/$REPO/pulls/$NUMBER/reviews/$REVIEW_ID/comments --paginate --jq '[.[].id]'   # → REVIEW_COMMENT_IDS
```

Then fetch the threads. The filter runs before anything reaches context: it drops resolved threads, threads not belonging to the review (pass `[]` for no review fragment, which keeps all), and threads with nothing actionable.

```bash
gh api graphql -f query='
query($owner:String!, $repo:String!, $number:Int!) {
  repository(owner:$owner, name:$repo) {
    pullRequest(number:$number) {
      reviewThreads(first:100) {
        nodes {
          id
          isResolved
          comments(first:50) {
            nodes { databaseId body author { login } path line diffHunk }
          }
        }
      }
    }
  }
}' -f owner="$OWNER" -f repo="$REPO" -F number="$NUMBER" --jq --argjson ids "$REVIEW_COMMENT_IDS" '
  def actionable: .body | (startswith("[no-bot]") or startswith("🤖")) | not;

  .data.repository.pullRequest.reviewThreads.nodes
  | map(select(.isResolved | not))
  | map(select($ids == [] or any(.comments.nodes[]; .databaseId as $d | $ids | index($d))))
  | map(select(any(.comments.nodes[]; actionable)))
  | map({threadId: .id, comments: [.comments.nodes[] | {
      databaseId, author: (.author.login // "(deleted user)"), path, line, body, diffHunk }]})'
```

If `gh api` rejects `--argjson`, inline the IDs into the filter instead. Paginate if `reviewThreads` has more than 100 nodes.

The review's top-level body (the summary written when submitting) is not a thread. Read it with `gh api repos/$OWNER/$REPO/pulls/$NUMBER/reviews/$REVIEW_ID --jq .body` and treat any concrete requests in it as extra items, replied to with `gh pr comment`.

Nothing to triage: say so and stop.

### 4. Triage each thread

Read the comment, the file and the surrounding code (the current file, not just `diffHunk`, which may be stale). Decide:

- **Valid**: real bug, correctness or security issue, reasonable style or simplification request, a legitimate question that exposes a gap.
- **Not valid**: already handled, out of scope, based on a misreading, or contradicts the repo's conventions. Say why with evidence from the code.
- **Needs the user**: a product or design call, or a question only they can answer. Don't guess; leave the thread open and list it in the final report.

Think before acting: state the verdict and one-line reason for each thread, then act. Group threads that share one fix.

### 5. Fix, commit, push

One commit per fix (or per group of threads sharing one), minimal change, matching surrounding code. Run the repo's tests or linters for the touched code when cheap.

```bash
git add <files>
git commit -m "fix(<scope>): <what changed>"     # conventional commits
```

Push once after all fixes (`git push`, `-u origin <branch>` if no upstream), so CI runs once. A failing hook: fix the cause and commit again. A rejected push: keep commits local, report it, never force push. Don't reply or resolve a thread whose fix did not reach the remote.

### 6. Reply

Start every reply with `🤖 ` so later runs skip it. Fixed: say what changed and cite the short SHA. Not fixed: say why, briefly and without defensiveness.

```bash
gh api repos/$OWNER/$REPO/pulls/$NUMBER/comments/$DATABASE_ID/replies -f body="🤖 <reply>"
```

Reply to the thread's first comment only, unless a later comment raises something new.

### 7. Resolve

Resolve a thread only if it is addressed: fixed and pushed, or the reply fully answers it. Leave it open if you disagree and want the reviewer to weigh in, or it needs the user.

```bash
gh api graphql -f query='
mutation($threadId:ID!) {
  resolveReviewThread(input:{threadId:$threadId}) { thread { isResolved } }
}' -f threadId="$THREAD_ID"
```

`FORBIDDEN` means no write/triage access on the repo; the mutation is fine. Report it and move on.

### 8. Report

A table: thread (`path:line`), reviewer, verdict, action (commit SHA or reason), resolved yes/no. Call out anything left open and why, and any unpushed commits.

## Gotchas

- Two IDs that are not interchangeable: replying needs the comment's numeric `databaseId`, resolving needs the thread's `threadId` (GraphQL node ID).
- The `pullrequestreview-` number is a REST review ID; it is not a GraphQL node ID and not a comment ID. Map it through the review's comments (step 3).
- Replying and resolving are outward-facing. Do them only after the fix is pushed.
