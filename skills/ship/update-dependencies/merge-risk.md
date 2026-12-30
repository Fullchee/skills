# Merge risk scales

The Merge risk pass rates five axes, and each one becomes a PR label (`review_helpers.py risk-labels`). A repo adds its own delivery paths, one-way triggers, files to strip and kinds of evidence in `docs/agents/review.md`.

## Reach: how far does a failure spread?

Pick the widest level that any changed file reaches. Ask which delivery path carries the change, and who notices first.

| Level         | Paths                                                                                  |
| ------------- | -------------------------------------------------------------------------------------- |
| `reach:devs`  | Docs, dev tooling, CI, and a change that ships only in a later build someone must start |
| `reach:users` | Code that a merge deploys to users, and a contract that other services or clients read  |

## Door: does a revert undo every effect?

- **`door:two-way`**: every effect lives in repo files or in what the next deploy replaces.
- **`door:one-way`**: something survives the revert. Name it. Common survivors are new data shapes, removed keys, changed API contracts and released builds. Others are secrets in git history, sent messages and server state changed by hand.

## Complexity: can a reviewer skim it?

Strip lockfiles, generated, vendored, deleted and renamed files first, plus the paths that `docs/agents/review.md` lists. Then count reviewable lines, top-level areas touched, and hard spots: new state, repeated branches, async work, auth, storage, API parsing and deploy steps.

| Level             | Rule                                                                                            |
| ----------------- | ----------------------------------------------------------------------------------------------- |
| `complexity:skim` | Under ~100 reviewable lines, one concept, no hard spot. Or mechanical or generated only.        |
| `complexity:read` | Up to ~400 reviewable lines, one or two concepts, at most one hard spot.                        |
| `complexity:deep` | Over ~400 lines, three or more concepts, or two or more hard spots. Any auth or storage change. |

Rate size and kind apart: a big mechanical diff is `skim`, and a small auth change is `deep`.

### Split a deep PR

For `complexity:deep`, report a `Low` finding in Not fixed. It proposes a stack of PRs, each based on the one below it. Report it whatever the other axes say. Never split the PR, because the author decides:

- **One concept per layer**, each rated `skim` or `read`, and each passing the check command alone.
- **Bottom first:** what others depend on, such as types, API contracts or a file move. Screens and docs go above. The suggested fix lists the layers in this order.
- **How the author builds it:** if `gh stack` is installed, with it. Else, as plain branches. The author opens each layer with `create-pr`, with the layer below as the base.
- **No finding:** if no split gives layers below `deep`, do not report one. Examples are one auth change, or concepts that cannot build apart. Give that reason in the Complexity row.

## Damage: how bad, and what does recovery take?

| Level           | Worst outcome                                    | Recovery                                            |
| --------------- | ------------------------------------------------ | --------------------------------------------------- |
| `damage:low`    | Layout, copy, dev or CI break                    | Revert in minutes                                   |
| `damage:medium` | One feature down                                 | Rollback and revert within the hour                 |
| `damage:high`   | Sign-in blocked, crash, data loss, leaked secret | Release, data repair or key rotation: hours to days |

## Evidence: does the PR prove its claims?

- **`evidence:verified`**: the real user path ran, from the user's action to the result they see. A mock counts only at the network boundary, such as the mocks that `docs/agents/review.md` lists. Proof is a test that fails without the change, screenshots, a recording, an end-to-end run or command output. Name each path that did not run, with the reason.
- **`evidence:unverified`**: at least one claim has no proof: it rests on reading alone, or on a mock inside the app. Name it.

Evidence does not change reach or door. It lets the reviewer trust a lower damage or complexity rating.

## How the axes combine

- **`High` finding**: all four of these hold: `door:one-way`, `reach:users`, `damage:high`, and no mitigation (a server flag, expand and contract, a staged rollout or a tested rollback).
- **`Medium` finding** for `door:one-way` with `reach:users`, or `complexity:deep` with `evidence:unverified`.
- **No finding** for a two-way change with low damage. The revert is the plan.
