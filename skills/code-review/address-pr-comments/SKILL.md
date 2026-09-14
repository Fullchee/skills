---
name: address-pr-comments
description: Triage the current branch's GitHub PR review comments left by other people, fix the valid ones via ponytail, reply to each, and resolve the threads that are addressed. Use when the user asks to address/triage/work through PR feedback, respond to reviewers, or resolve PR comments.
user-invocable: true
---

# PR comment triage

Work through every review comment on this branch's PR that you didn't write, fix what's valid, reply to all of them, resolve what's addressed.

## Steps

### 1. Resolve PR, repo, and your identity

```bash
gh pr view --json number -q .number
gh repo view --json nameWithOwner -q .nameWithOwner
gh api user --jq .login
```

No PR found → tell the user and stop.

### 2. Fetch review threads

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
            nodes { id databaseId body author { login } path line url }
          }
        }
      }
    }
  }
}' -f owner="$OWNER" -f repo="$REPO" -F number="$PR_NUMBER"
```

Triage threads where `isResolved` is `false` and at least one comment's `author.login` isn't yours. Skip the rest.

(General PR comments have no resolve concept. List them with `gh pr view --json comments`, reply the same way, skip step 5.)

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

- `databaseId` (numeric) is what the reply endpoint wants, not the GraphQL `id` (node ID like `PRRC_...`). Resolving a thread is the reverse: it needs the thread's `id`, not any comment's `databaseId`.
- `resolveReviewThread` requires write/triage access to the repo. It fails with a `FORBIDDEN` GraphQL error (not a syntax error) if you lack permission. Expected on repos you don't own; the mutation itself is correct.
- A thread can have multiple comments (a back-and-forth). Only the first comment needs a reply; only reply again if a later comment raises something new.
