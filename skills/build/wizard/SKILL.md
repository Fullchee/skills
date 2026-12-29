---
name: wizard
description: Generate an interactive bash wizard that walks a human through steps only they can perform. Use when provisioning infrastructure, setting up credentials or CI secrets, walking an unfamiliar third-party dashboard, or running a one-off migration or cutover. Don't invoke this for steps the agent can perform itself.
---

# Wizard

A **wizard** is a bash script that walks a human, step by step, through a manual procedure that's tedious to do by hand and tedious to re-explain to an AI every time. It opens each URL, says exactly what to click and copy, captures the values, writes them where they belong (`.env`, GitHub secrets), confirms at every stage, and shows how many stages are left. It might configure third-party services, run a one-off migration, or move the project from one state to another.

The delightful UX is already solved by [template.sh](template.sh): stage dividers with progress, numbered steps, confirmation gates, cross-platform URL opening (including WSL), hidden secret entry, idempotent `.env` upserts, `gh secret`/`gh variable` writes, and a closing summary. **Your job is only to scope the procedure and author its stages.** The library above the `STAGES` marker is identical in every wizard; that consistency is the point: never hand-edit it.

A wizard is a one-time script by default. Save it to `~/.local/share/wizards/`, outside the repo. Do not save it to the session scratchpad. The human runs the wizard later, and a session restart can delete the scratchpad first. Make `cd "<absolute repo path>"` the first line of its `run_wizard`, because `.env` and `gh` use the current folder. When the job is done, delete the wizard. If the user wants a repeatable setup path, commit the wizard to the repo's `scripts/` folder. A new-machine setup that the docs link to is an example.

## Process

### 1. Scope the procedure

Work out every manual step the human must take and every value that gets captured along the way. Read the repo first, don't ask cold:

- For setup: `.env`, `.env.example`, `.env.*`, `README`, `docker-compose*`, framework config, and `.github/workflows/*` (every `secrets.*` / `vars.*` reference is a value the wizard must produce).
- For a migration or transition: the current state, the target state, and the irreversible actions between them.

Then show the user the ordered list of stages and the values each produces, and confirm: they may add, drop, or reorder.

**Done when:** every stage is named in order, and for each captured value you know (a) where the human gets it, (b) where it's written (`.env`, a GitHub secret, both, or nowhere; some stages are pure actions), and (c) whether it's secret (hidden entry) or public.

### 2. Map each stage's journey

For each stage, write the precise path a human follows: which URL to open, what to do there, where a value is shown, which variable it fills: e.g. "Dashboard → Developers → API keys → Reveal test key → copy". Where you don't actually know the current UI or the exact command, say so and ask the user or check the docs: never invent steps that may not exist.

**Done when:** every stage traces to concrete instructions a stranger could follow.

### 3. Author the wizard

Copy `template.sh` to the target path. Replace the example stage with one `stage` per step, in dependency order. Use the library helpers: `stage`, `step`, `note`/`say`, `open_url`, `ask`/`ask_secret`, `write_env`, `set_secret`/`set_var`, `pause`/`confirm`. Set `TOTAL_STAGES` to the number of stages you wrote.

Hold the bar the template sets: open the URL before asking for its value, use `ask_secret` for anything secret, `write_env` every persisted value, `set_secret` only the values CI actually needs, and `confirm` before any irreversible action. Keep a stage to one focused task. Keep the library above the marker whole, unused helpers included: the template already tells shellcheck they're expected.

The human switches between browser and terminal, so write every stage to be **scannable**:

- **One action per `step`**: split "click X, then copy Y" into two steps.
- **Verb first, exact label**: `step "Click \"Reveal test key\""`, using the button or field name as the page shows it.
- **Reasons in one `note`**: a single dim line, only when the human needs the why.
- **Proof under its step**: call `write_env`, `set_secret` or `set_var` right after the `ask` that captured the value, or after the second `ask` of a pair, so its `✓` line prints under that step. Finished stages stay on screen, so the human can scroll up and check them.
- **Pairs together**: when two values only work as a pair, such as a client ID and its secret, `ask` for both before you write either one. A human who stops between them then keeps the old pair whole.

**Done when:** every value from step 1 is captured, each `✓` prints under the step that produced it (for a pair, under the second), and every `step` holds one action.

### 4. Verify and hand off

- `bash -n <script>`, then `shfmt --write <script>` and `shellcheck <script>`; both must pass. shfmt reads the repo's `.editorconfig`. Missing tools: `brew install shellcheck shfmt`.
- `chmod +x <script>`.
- Don't run it end-to-end yourself: it opens browsers and blocks on human input. Trace it statically instead: every value from step 1 is captured and lands where step 1 said, and every `set_secret` name exactly matches a `secrets.*` reference in CI.
- Tell the user to run it in a separate terminal: Claude Code's `!` sends no keyboard input, so the first prompt ends the script. If it's a repeatable setup path, commit it and link it from the README so the next person runs the script instead of asking an AI.
