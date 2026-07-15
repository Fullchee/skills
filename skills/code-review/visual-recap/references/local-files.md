# Local files — single source of truth

This file is the canonical contract for fully local, no-external-service
planning and recaps. It is shared word for word by `/visual-plan` and
`/visual-recap`. Read it in full before authoring a recap; every plan and recap
under this skill is local-only — no plan/recap content is ever sent anywhere.

<!-- SHARED-CORE:local-files START -->

**Everything stays on the user's machine.** Nothing about a plan or recap —
content, diagrams, wireframes, comments — is ever sent to an external service.
The only surface is a local folder of MDX files plus a local preview.

The local-files contract:

- **Read context locally.** Read source, diff, and stat context from local
  files and shell commands only.
- **Resolve the block catalog from the bundled references.** Use
  `references/wireframe.md` in this skill directory, plus `/visual-plan`'s
  `references/document-quality.md` and `references/canvas.md`, for the block
  types, MDX tags, and prop shapes — do not author from memory. Copy the
  examples in those files verbatim for whitespace-sensitive fields: `checklist`
  items need `id` and `label`; `question-form` questions need `id`, `title`,
  and `mode`, and each option needs `id` and `label`; and
  `Code` / `AnnotatedCode` / `Diff` content should be encoded as a JSON string
  (or a static template literal with no `${...}` interpolation) so multiline
  code round-trips cleanly.
- **Write a local MDX folder.** Use `plans/<slug>/` to check the artifact into
  the repo, or a repo-ignored/temporary folder (for example
  `.local/plans/<slug>/` or a path under the project's scratch directory) when
  it should not be checked in. The folder holds `plan.mdx`, optional
  `canvas.mdx`, optional `prototype.mdx`, and optional `.plan-state.json`. Set
  `kind: "recap"` in the frontmatter/state. Use that exact folder as
  `<plan-dir>` in the rest of this workflow.
- **Check, then preview.** Lint the MDX for well-formedness and valid block
  tags/props before any preview — treat this as an offline check, not a
  guarantee the recap renders pixel-perfect. Then render `<plan-dir>` with
  whatever local MDX preview tooling the project already has (a dev server, a
  static MDX renderer, or simply opening the rendered output in a browser or
  editor preview). Report the local path (and local URL, if a preview server is
  running) so the user can open it. In a fully offline environment, hand off
  the `<plan-dir>` path directly and note that a rendered preview needs
  whatever local tooling the project uses for MDX.
- **Feedback is file/chat feedback.** Update the MDX files directly, rerun the
  check, and refresh the preview when one is running. Summarize the new local
  path or URL. There is no hosted commenting, sharing, screenshot, or history
  feature — feedback always comes through the chat or direct file edits.

<!-- SHARED-CORE:local-files END -->
