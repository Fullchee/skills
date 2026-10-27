# Re-runs

A second run on the same ticket and checkout reshoots only the scenes whose behaviour changed since the last recorded run. It reuses everything else: the spec, `scope.json`, the shots, the results, and the uploads. `delta.ts` printed:

- `BEFORE_AFTER=yes`: the earlier run was before/after, so this one is too. Read [before-after.md](before-after.md).
- `CHANGED`: PR files edited since the last run (formatting-only edits, and files touched only by a merge from the base, are left out). `DIFF` is the command that shows those edits.
- `SCENES`: `rerun` or `keep` per scene, with the reason. A scene is `rerun` when a file in its `paths` or `lines` changed, it failed last run, or it's new.
- `UNMAPPED`: changed files no scene lists.
- `LINES`: kept scenes' `lines` it moved past edits above them. It has already updated `shots/scenes.json`. A line "in an edited hunk" means the scene must be reshot, or its line moved by hand.

## Steps

1. **Decide.** Read the ticket again, and run the `DIFF` command (not the whole PR diff). Set each scene to reshoot or keep:
   - Keep a `rerun` scene whose files changed without changing what the browser shows: a rename, refactor, comment, log line, type, or test-only edit. Say why in the report.
   - An `UNMAPPED` file, or a ticket scenario that is neither in the spec nor in `scope.json`'s `skipped`, may be new behaviour. Scope it (step 3) and map it (step 4) as on a first run, and add a test.
   - Done when every scene is reshoot or keep. When none is reshot or added, skip to step 5.
2. **Spec.** Edit only the reshot and new tests in `$SPEC_DIR/$TICKET.spec.ts`. Copy each `LINES` move into the spec's `SCENES`.
3. **Scope.** Edit `$SPEC_DIR/scope.json` only where this change matters: the summary, the reshot or new callers' rows, and the `skipped` reasons. A run recorded before `scope.json` existed has none: write it from the summary, table, and ⏭️ sections of `$SPEC_DIR/last-section.md`.
4. **Run** only those tests: `app/frontend/app/tests/pr/run.sh $TICKET -g "<title>|<title>"`. Titles are a regex, so escape special characters. The skipped tests keep their last results. For before/after, use `tests/pr/before-after.sh $TICKET -g "<title>|<title>"`, which keeps the other scenes' shots. Iterate as in step 6. Then **Look** at the reshot scenes' images only.
5. **Publish.** Call the reshot and new scene keys `$CHANGED` (comma-separated).
   - Something reshot: `$SKILL_DIR/publish/publish.sh $TICKET --changed $CHANGED [--before-after]`. The Jira comment shows only those scenes, and the others link the comment that last showed them. The PR description shows every scene, and kept images reuse their earlier uploads. The zip is re-attached only when the spec or harness changed.
   - Nothing reshot: if `LINES` moved anything and `HEAD_PUSHED=yes`, run `node $SKILL_DIR/publish/pr-comments.ts $SPEC_DIR` so the line comments sit on the current lines. Then run `node $SKILL_DIR/rerun/record.ts $SPEC_DIR --base $BASE [--before-after]`.
6. **Report** as in step 9, adding which scenes were reshot and why, which were kept, and the commit they're unchanged since.
