---
name: address-review
description: Triage a GitHub PR's review comments, from this branch's PR or from a PR/review link (e.g. https://github.com/org/repo/pull/123#pullrequestreview-456). Judge each comment, fix the valid ones, commit and push, reply, and resolve the threads that are addressed. Use when the user asks to address/triage/work through PR feedback, respond to reviewers, or resolve PR comments, or pastes a PR/review URL.
user-invocable: true
argument-hint: "[github PR, review or comment url (default: this branch's PR)]"
---

# Address a PR review

Work through every comment of one review, one comment, or the whole PR: decide if it is valid, fix it, push, reply, resolve. With no argument the target is this branch's PR. A link targets any PR, review or comment.

Comments the user wrote themselves (notes to self on their own PR) count. Two kinds are skipped:

- **`[no-bot]` prefix**: meant for a human. Leave it alone.
- **`🤖` prefix**: a reply this skill posted earlier. Replies go out under the user's login, so the marker is the only way to tell them from the user's own comments.

With no link, address only **review comments**: comments that ask for a change, raise a problem or ask a question. Ignore **context comments**: comments that explain or add background to the PR (what a change does, why it was made, screenshots, testing notes, links, a changelog). Context comments need no fix, no reply and no resolve. Doubt: treat the comment as a review comment.

## Steps

### 1. Resolve the target

- **No argument:** this branch's PR, every review comment on it (see above). No PR found: tell the user and stop.

  ```bash
  gh pr view --json number,url                           # → NUMBER
  gh repo view --json nameWithOwner -q .nameWithOwner    # → OWNER/REPO
  ```

- **Link:** `https://github.com/OWNER/REPO/pull/NUMBER[#pullrequestreview-REVIEW_ID]`. Also accept `#discussion_rNNN` (one comment) and no fragment (every unresolved thread). Anything else: say what you need and stop.

The target is a **whole PR** when there is no argument or the link has no fragment.

### 2. Get onto the PR's branch

```bash
gh pr view $NUMBER -R $OWNER/$REPO --json headRefName,headRepositoryOwner,isCrossRepository,state
```

Follow step 1 of [push-fixes](../push-fixes/SKILL.md). A cross-repo PR you can't push to: still triage and reply, but keep fixes local.

### 3. Fetch the threads

For a `pullrequestreview-` link, first get the review's comment IDs:

```bash
gh api repos/$OWNER/$REPO/pulls/$NUMBER/reviews/$REVIEW_ID/comments --paginate --jq '[.[].id]'   # → REVIEW_COMMENT_IDS
```

Then fetch the threads. The filter runs before anything reaches context: it drops resolved threads, threads not belonging to the review (pass `[]` for no review fragment, which keeps all), threads with nothing actionable, and threads whose last comment is our `🤖` reply (nothing new since). Don't fetch threads raw and filter by reading them.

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
  | map(select(.comments.nodes | last | .body | startswith("🤖") | not))
  | map({threadId: .id, comments: [.comments.nodes[] | {
      databaseId, author: (.author.login // "(deleted user)"), path, line, body, diffHunk }]})'
```

If `gh api` rejects `--argjson`, inline the IDs into the filter instead. Paginate if `reviewThreads` has more than 100 nodes.

Skipped comments stay in a thread as context; threads made up only of skipped comments are already gone.

**General PR comments** (not threads) need a separate fetch, only when the target is a whole PR. Apply the prefix rule by hand: skip `[no-bot]` and `🤖` comments, and any comment a later `🤖` reply already answers.

```bash
gh pr view $NUMBER -R $OWNER/$REPO --json comments -q '.comments[] | {author: .author.login, body}'
```

General comments have no resolve: reply with `gh pr comment`, and skip step 7 for them.

For a `pullrequestreview-` link, the review's top-level body (the summary written when submitting) is not a thread. Read it with `gh api repos/$OWNER/$REPO/pulls/$NUMBER/reviews/$REVIEW_ID --jq .body` and treat any concrete requests in it as extra items, replied to with `gh pr comment`.

With no link, drop context comments now, thread or general. Judge by content, not author: the PR author often explains a change in a thread too. Keep a thread when any comment in it is a review comment. List the dropped comments in the final report.

Nothing to triage: say so and stop.

### 4. Triage each thread

Read the comment, the file and the surrounding code (the current file, not just `diffHunk`, which may be stale). Decide:

- **Valid**: real bug, correctness or security issue, reasonable style or simplification request, a legitimate question that exposes a gap.
- **Not valid**: already handled, out of scope, based on a misreading, or contradicts the repo's conventions. Say why with evidence from the code.
- **Needs the user**: a product or design call, or a question only they can answer. Don't guess; leave the thread open and list it in the final report.

Think before acting: state the verdict and one-line reason for each thread, then act. Group threads that share one fix.

### 5. Fix, commit, push

One commit per fix (or per group of threads sharing one), minimal change, matching surrounding code. Run the repo's tests or linters for the touched code when cheap. Commit and push as [push-fixes](../push-fixes/SKILL.md) steps 2–4 say. Don't reply or resolve a thread whose fix did not reach the remote.

### 6. Reply

Start every reply with `🤖 ` so later runs skip it. Fixed: say what changed and cite the short SHA. Not fixed: say why, briefly and without defensiveness.

```bash
gh api repos/$OWNER/$REPO/pulls/$NUMBER/comments/$DATABASE_ID/replies -f body="🤖 <reply>"
```

Reply to the thread's first comment only, unless a later comment raises something new. A general PR comment gets `gh pr comment $NUMBER -R $OWNER/$REPO --body "🤖 <reply>"`.

### 7. Resolve

Resolve a thread only if it is addressed: fixed and pushed, or the reply fully answers it. That includes threads the user started. Leave it open if you disagree and want the reviewer to weigh in, or it needs the user (e.g. a question only they can answer).

```bash
gh api graphql -f query='
mutation($threadId:ID!) {
  resolveReviewThread(input:{threadId:$threadId}) { thread { isResolved } }
}' -f threadId="$THREAD_ID"
```

`FORBIDDEN` is a GraphQL error (not a syntax error) that means no write/triage access on the repo, expected on repos you don't own; the mutation is fine. Report it and move on.

### 8. Report

A table: thread (`path:line`), reviewer, verdict, action (commit SHA or reason), resolved yes/no. Call out anything left open and why, and any unpushed commits.

## Gotchas

- Two IDs that are not interchangeable: replying needs the comment's numeric `databaseId`, resolving needs the thread's `threadId` (GraphQL node ID).
- The `pullrequestreview-` number is a REST review ID; it is not a GraphQL node ID and not a comment ID. Map it through the review's comments (step 3).
- Replying and resolving are outward-facing. Do them only after the fix is pushed.
