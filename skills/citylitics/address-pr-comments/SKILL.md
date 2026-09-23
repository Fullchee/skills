---
name: address-pr-comments
description: Triage the current branch's GitHub PR review comments (including your own, unless prefixed `[no-bot]`), fix the valid ones via ponytail, reply to each, and resolve the threads that are addressed. Use when the user asks to address/triage/work through PR feedback, respond to reviewers, or resolve PR comments.
user-invocable: true
---

# PR comment triage

Work through every review comment on this branch's PR, fix what's valid, reply to all of them, resolve what's addressed.

That includes comments the user wrote themselves (notes-to-self on their own PR). Two kinds of comments are skipped:

- **`[no-bot]` prefix**: meant for a human, not this skill. Leave it alone.
- **`🤖` prefix**: a reply this skill posted on an earlier run. Replies go out under the user's login, so this marker is the only way to tell them apart from the user's own comments.

## Steps

### 1. Resolve PR and repo

```bash
gh pr view --json number -q .number                    # → PR_NUMBER
gh repo view --json nameWithOwner -q .nameWithOwner    # → OWNER/REPO
```

No PR found → tell the user and stop.

### 2. Fetch review threads

The `--jq` filter is load-bearing: it drops resolved threads and threads with nothing
actionable *before* they reach context. A comment is actionable unless it starts with
`[no-bot]` or `🤖`. Don't fetch the threads raw and filter by reading them — on a busy
PR that's most of the payload wasted.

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
            nodes { databaseId body author { login } path line }
          }
        }
      }
    }
  }
}' -f owner="$OWNER" -f repo="$REPO" -F number="$PR_NUMBER" --jq '
  def actionable: .body | (startswith("[no-bot]") or startswith("🤖")) | not;

  .data.repository.pullRequest.reviewThreads.nodes
  | map(select(.isResolved | not))
  | map(select(any(.comments.nodes[]; actionable)))
  | map({
      threadId: .id,
      comments: [.comments.nodes[] | {
        databaseId,
        author: (.author.login // "(deleted user)"),
        path,
        line,
        body
      }]
    })'
```

Every thread that comes back needs triage. Skipped comments are kept *within* a
thread as context; threads made up only of skipped comments are already gone.

Empty array → nothing to triage. Say so and stop.

General PR comments have no resolve concept. List them with the body only, reply the
same way, and skip step 5. Apply the same prefix rule by hand: skip comments
starting with `[no-bot]` or `🤖`, and any comment a later `🤖` reply already answers.

```bash
gh pr view --json comments -q '.comments[] | {author: .author.login, body}'
```

### 3. For each actionable comment

Read the comment and its file/line. Valid: real bug, correctness/security issue, reasonable style or simplification request, legitimate question. Not valid: already handled, out of scope, misunderstanding.

**Valid** → invoke the `/ponytail:ponytail` skill to make the minimal fix. Commit it:

```bash
git add <files>
git commit -m "Address review comment: <short description>"
git push
```

**Not valid** → make no code change, but still reply explaining why.

### 4. Reply

Review thread comment:

```bash
gh api repos/$OWNER/$REPO/pulls/$PR_NUMBER/comments/$DATABASE_ID/replies -f body="<reply>"
```

General PR comment:

```bash
gh pr comment $PR_NUMBER --body "<reply>"
```

Start every reply with `🤖 ` so the next run recognizes it as a bot reply and skips it.

If you fixed it, say what changed and reference the commit. If you didn't, say why (already handled, out of scope, disagreement + reasoning).

### 5. Resolve

Only if the concern is now addressed (fixed, or the reply fully answers it):

```bash
gh api graphql -f query='
mutation($threadId:ID!) {
  resolveReviewThread(input:{threadId:$threadId}) {
    thread { isResolved }
  }
}' -f threadId="$THREAD_ID"
```

Leave the thread unresolved if the point is still open or you disagree and want the reviewer to weigh in.

Resolve threads the user started too, same rule. A thread whose actionable comment is from the user and still needs their input (e.g. a question only they can answer) stays open.

## Gotchas

- Two different IDs, and they are not interchangeable. Replying wants the comment's numeric `databaseId`; resolving wants the thread's `threadId` (an opaque GraphQL node ID). The step 2 filter returns exactly these two and nothing else.
- `resolveReviewThread` requires write/triage access to the repo. It fails with a `FORBIDDEN` GraphQL error (not a syntax error) if you lack permission. Expected on repos you don't own; the mutation itself is correct.
- A thread can have multiple comments (a back-and-forth). Only the first comment needs a reply; only reply again if a later comment raises something new.
- An unresolved thread you already replied to (left open on purpose) comes back on the next run, because its original comment is still actionable. If the latest comment is your `🤖` reply, nothing new has been said. Skip it.
