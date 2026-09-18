---
name: address-pr-comments
description: Triage the current branch's GitHub PR review comments left by other people, fix the valid ones via ponytail, reply to each, and resolve the threads that are addressed. Use when the user asks to address/triage/work through PR feedback, respond to reviewers, or resolve PR comments.
user-invocable: true
---

# PR comment triage

Work through every review comment on this branch's PR that you didn't write, fix what's valid, reply to all of them, resolve what's addressed.

## Steps

### 1. Resolve PR and repo

```bash
gh pr view --json number -q .number                    # → PR_NUMBER
gh repo view --json nameWithOwner -q .nameWithOwner    # → OWNER/REPO
```

No PR found → tell the user and stop.

Your own login comes back from the query in step 2 as `viewer.login`, so there's no separate identity call.

### 2. Fetch review threads

The `--jq` filter is load-bearing: it drops resolved threads and threads only you
commented on *before* they reach context. Don't fetch the threads raw and filter by
reading them — on a busy PR that's most of the payload wasted.

```bash
gh api graphql -f query='
query($owner:String!, $repo:String!, $number:Int!) {
  viewer { login }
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
  .data.viewer.login as $me
  | .data.repository.pullRequest.reviewThreads.nodes
  | map(select((.isResolved | not) and any(.comments.nodes[]; .author.login != $me)))
  | map({threadId: .id,
         comments: [.comments.nodes[]
                    | {databaseId, author: (.author.login // "(deleted user)"), path, line, body}]})'
```

Every thread that comes back needs triage. Your own replies are kept *within* a
thread as context; threads where you're the only author are already gone.

Empty array → nothing to triage. Say so and stop.

General PR comments have no resolve concept. List them with the body only, reply the
same way, and skip step 5:

```bash
gh pr view --json comments -q '.comments[] | {author: .author.login, body}'
```

### 3. For each comment not written by you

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

## Gotchas

- Two different IDs, and they are not interchangeable. Replying wants the comment's numeric `databaseId`; resolving wants the thread's `threadId` (an opaque GraphQL node ID). The step 2 filter returns exactly these two and nothing else.
- `resolveReviewThread` requires write/triage access to the repo. It fails with a `FORBIDDEN` GraphQL error (not a syntax error) if you lack permission. Expected on repos you don't own; the mutation itself is correct.
- A thread can have multiple comments (a back-and-forth). Only the first comment needs a reply; only reply again if a later comment raises something new.
