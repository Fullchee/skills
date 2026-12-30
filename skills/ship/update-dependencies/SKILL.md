---
name: update-dependencies
description: Land the Renovate updates that automerge leaves behind, majors and stuck PRs, after rating and testing their merge risk.
disable-model-invocation: true
argument-hint: "[PR number, URL or package (default: every one)]"
---

# Update dependencies

Renovate automerges routine updates. This skill takes the **leftovers** in the current repo: every major, and every Renovate PR that is **stuck** (a failed check or a conflict). Each one ends merged, or open with a comment that says what blocks it.

## 1. List the leftovers

- **Open PRs**: `gh pr list --app renovate --json number,title,labels,mergeable,statusCheckRollup`. Keep the majors and the stuck ones; automerge owns the rest.
- **Majors with no PR**: read the body of the open "Dependency Dashboard" issue. Tick the box of each major under "Awaiting Schedule", and Renovate opens its PR on its next run. Work on the open PRs meanwhile. If a PR has not appeared by the end, report it as requested.

Leave updates under "Pending Status Checks": they are younger than the repo's minimum release age, which stays as it is. Leave updates whose PR a person closed.

Done when every leftover has a PR, a ticked box or a reason to leave it.

## 2. Land each PR, one at a time

Each merge changes the lockfile under the others, so finish one PR before you start the next.

1. **Get the branch.** Follow [push-fixes](../../review/push-fixes/SKILL.md) step 1. On a lockfile conflict, merge the base, then regenerate the lockfile with the package manager.
2. **Read what changed.** Read the release notes for every version between the old and the new one, then grep for each breaking change in the code and config that use the package. Done when each breaking change is marked as used here or not.
3. **Fix it.** Install, then run the check command that the repo's `AGENTS.md` names. Fix the code or config until it passes. Adopt the new behavior; a pin, an override or a disabled rule needs a reason in the commit.
4. **Rate the merge risk** on the five axes in [merge-risk.md](merge-risk.md). Rate the package's job in this repo, not the size of the version bump: a lint tool is `reach:devs` even at a major.
5. **Prove it.** For `reach:users`, `door:one-way` or `damage:high`, passing checks are not enough. Find a way to run the real path that uses the package, on the old version and then the new one, and compare. Try in this order:
   - a test that covers the path, written now if none exists and kept in the PR
   - the app on local or seeded data, driven through the path
   - a script that feeds both versions the same input, such as a copy of stored data read by the new version

   Use local or copied data, never production writes. Done when the evidence is `evidence:verified`, or when each of the three has a reason it cannot work.
6. **Push** your commits as push-fixes says, once step 5 is done: green checks can make Renovate automerge the PR.
7. **Merge or leave open.**
   - `evidence:verified`, or a risk that step 5 does not cover: wait for its checks with `gh pr checks <n> --watch`, then run `gh pr merge <n> --squash`. If the branch is behind its base, run `gh pr update-branch <n>` and wait again.
   - Otherwise, leave it open. Comment the risk, what you tried and the one thing that would unblock it. If your last comment already says so, add nothing.

After each merge, check the base branch's CI run. If it fails because of the update, revert the merge and comment the first error on the PR.

## 3. Report

- **Merged**: one line per PR, with its risk, the proof and any fix.
- **Left open**: one line per PR, with what blocks it.
- **Requested**: majors whose PR Renovate has not opened yet.
- **After the merge**: any step that the repo's docs require for these packages, such as a new app build.
