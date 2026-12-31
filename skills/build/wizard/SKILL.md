---
name: wizard
description: Get through a manual procedure with as little human work as possible. Claude does each step it can with a CLI, an MCP tool, Chrome or computer use, and writes an interactive bash wizard only when enough human steps remain. Use when provisioning infrastructure, setting up credentials or CI secrets, working through an unfamiliar third-party dashboard, or running a one-off migration or cutover.
---

# Wizard

A **wizard** is a bash script that walks a human, step by step, through a manual procedure that's tedious to do by hand and tedious to re-explain to an AI every time. It opens each URL, says exactly what to click and copy, captures the values, writes them where they belong (`.env`, GitHub secrets), confirms at every stage, and shows how many stages are left. It might configure third-party services, run a one-off migration, or move the project from one state to another.

The delightful UX is already solved by [template.sh](template.sh): stage dividers with progress, numbered steps, confirmation gates, cross-platform URL opening (including WSL), hidden secret entry, idempotent `.env` upserts, `gh secret`/`gh variable` writes, and a closing summary. **When you write one, author only its stages.** The library above the `STAGES` marker is identical in every wizard; that consistency is the point: never hand-edit it.

A wizard is a one-time script by default. Save it to `~/.local/share/wizards/`, outside the repo. Do not save it to the session scratchpad. The human runs the wizard later, and a session restart can delete the scratchpad first. Make `cd "<absolute repo path>"` the first line of its `run_wizard`, because `.env` and `gh` use the current folder. When the job is done, delete the wizard. If the user wants a repeatable setup path, commit the wizard to the repo's `scripts/` folder. A new-machine setup that the docs link to is an example.

## Process

### 1. Scope the procedure

Work out every step of the procedure and every value that gets captured along the way. Read the repo first, don't ask cold:

- For setup: `.env`, `.env.example`, `.env.*`, `README`, `docker-compose*`, framework config, and `.github/workflows/*` (every `secrets.*` / `vars.*` reference is a value the procedure must produce).
- For a migration or transition: the current state, the target state, and the irreversible actions between them.

**Done when:** every step is named in order, and for each captured value you know (a) where the human gets it, (b) where it's written (`.env`, a GitHub secret, both, or nowhere; some steps are pure actions), and (c) whether it's secret or public.

### 2. Give each step an owner

Look through your tools and skills, deferred ones included (`ToolSearch`), then make one read-only call to prove that each one you plan to use responds. For Chrome, open the dashboard in a new tab: this shows that the extension is connected and that the human is signed in.

Only the human does these steps, even when a tool can:

- Sign in, or pass 2FA, a passkey prompt or a CAPTCHA.
- Create an account, pay, or accept legal terms.
- Show, copy or create a secret, even a masked one. You can create it only when the docs or the command make clear that nothing displays it, not even masked.

Give each other step to the first owner that can do it:

1. **A CLI, API or MCP tool**: `gh`, `gcloud`, or a connector for that service.
2. **Claude in Chrome** (`mcp__claude-in-chrome__*`): any web dashboard. It uses the human's own sign-ins.
3. **Computer use** (`mcp__computer-use__*`, or a skill that drives desktop apps): native apps only. Its access to browsers is read-only.
4. **The human**: any step that no tool above can do.

If a web step falls to the human only because Chrome is not connected, ask them once to connect it.

Then show the user one ordered table: step, owner, value produced and where it goes. Mark each irreversible step. Confirm it once: they may add, drop, or reorder.

**Done when:** every step has an owner, every human step names which reason above applies, and the user agreed to the table.

### 3. Do your steps, then choose how to ask for the rest

Work through the table in order. Ask again right before each irreversible step, and before one that grants access or makes something public.

**Keep secrets out of the conversation.** A screenshot, page read or command output that shows a secret puts it in the transcript. Fill in the form up to the button that shows the secret, then hand over: the human clicks it, copies the value, and closes the page only after you save the value. Then move the value from the clipboard without printing it, and clear the clipboard once it is saved:

```bash
if [[ "$(pbpaste)" == sk_test_* ]] && pbpaste | gh secret set STRIPE_SECRET_KEY --repo <owner>/<repo>; then
  pbcopy </dev/null
else
  echo "not saved" >&2
fi
```

Test the prefix that the docs give, or else the length, because the clipboard can hold something else. `pbpaste` and `pbcopy` are for macOS: use `wl-paste` and `wl-copy --clear`, or `xclip`, on Linux, and `powershell.exe Get-Clipboard | tr -d '\r'` and `clip.exe` on WSL. For `.env`, replace the old line and quote the value, as `write_env` in the template does.

This works only when your shell runs on the human's computer. Otherwise the human saves the value, never in chat: `gh secret set <NAME> --repo <owner>/<repo>` in their own terminal, or an editor for `.env`.

For the human steps, pick the first that fits:

- **Repeatable setup:** the user wants a path that the next person runs without an AI. Write the wizard with every step in it, yours included.
- **None left:** write no script.
- **Up to five steps:** write no script. Ask in chat, one step at a time, when you reach it. Open the page first, and give the button label that you read on it.
- **More than five steps:** write the wizard for those steps, plus any of yours that one of them waits for.

**Done when:** every step you own, except one that waits for the wizard, is done and checked at its destination (for example, `gh secret list` shows the name and a new date), and every human step is either done or goes in the wizard. If you wrote no script, report what is set up and stop here.

### 4. Map each stage's journey

For each stage of the wizard, write the precise path a human follows: which URL to open, what to do there, where a value is shown, which variable it fills: e.g. "Dashboard → Developers → API keys → Reveal test key → copy". Where you don't actually know the current UI or the exact command, say so and ask the user or check the docs: never invent steps that may not exist.

**Done when:** every stage traces to concrete instructions a stranger could follow.

### 5. Author the wizard

Copy `template.sh` to the target path. Replace the example stage with one `stage` per step, in dependency order. Use the library helpers: `stage`, `step`, `note`/`say`, `open_url`, `ask`/`ask_secret`, `write_env`, `set_secret`/`set_var`, `pause`/`confirm`. Set `TOTAL_STAGES` to the number of stages you wrote.

Hold the bar the template sets: open the URL before asking for its value, use `ask_secret` for anything secret, `write_env` every persisted value, `set_secret` only the values CI actually needs, and `confirm` before any irreversible action. Keep a stage to one focused task. When a stage commits from a fresh `git worktree`, pass `--no-verify`: the worktree has no installed packages, so the hooks fail. Keep the library above the marker whole, unused helpers included: the template already tells shellcheck they're expected.

The human switches between browser and terminal, so write every stage to be **scannable**:

- **One action per `step`**: split "click X, then copy Y" into two steps.
- **Verb first, exact label**: `step "Click \"Reveal test key\""`, using the button or field name as the page shows it.
- **Reasons in one `note`**: a single dim line, only when the human needs the why.
- **Proof under its step**: call `write_env`, `set_secret` or `set_var` right after the `ask` that captured the value, or after the second `ask` of a pair, so its `✓` line prints under that step. Finished stages stay on screen, so the human can scroll up and check them.
- **Pairs together**: when two values only work as a pair, such as a client ID and its secret, `ask` for both before you write either one. A human who stops between them then keeps the old pair whole.

**Done when:** every value that the wizard owns is captured, each `✓` prints under the step that produced it (for a pair, under the second), and every `step` holds one action.

### 6. Verify and hand off

- `bash -n <script>`, then `shfmt --write <script>` and `shellcheck <script>`; both must pass. shfmt reads the repo's `.editorconfig`. Missing tools: `brew install shellcheck shfmt`.
- `chmod +x <script>`.
- Don't run it end-to-end yourself: it opens browsers and blocks on human input. Trace it statically instead: every value that the wizard owns is captured and lands where step 1 said, and every `set_secret` name exactly matches a `secrets.*` reference in CI.
- Tell the user to run it in a separate terminal: Claude Code's `!` sends no keyboard input, so the first prompt ends the script. If it's a repeatable setup path, commit it and link it from the README so the next person runs the script instead of asking an AI.
- After the human runs it, do your steps that waited for it, and check them.
