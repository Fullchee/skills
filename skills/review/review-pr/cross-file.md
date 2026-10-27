# Cross-file rules

Checked once on the whole diff by the Cross-file pass, not per bucket: each needs to see every changed file.

- Flag (never fix) a PR that moves or renames a file and edits it heavily enough that git no longer shows it as a rename: suggest a move-only PR first, then the edits.
- **Shotgun Surgery** (possible smell, never a hard violation): one logical change that forces edits across many files. Gather what changes together into one module.
- The same `if` or `switch` on the same value at several sites means a missing map or dispatcher. Replace them with one that every site shares.
- Reuse the existing helper instead of writing a near-copy, including one added in another file of the same PR.
- A new API that keeps the old one alive: move every caller in the same PR and delete the old path, unless outside consumers still need it.
- Delete code the change leaves unused: functions, components, constants, imports. Check across files: a caller removed in one file can orphan a function in another.
