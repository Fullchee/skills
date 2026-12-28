---
name: handoff-orca
description: Run /handoff to write a handoff document to the OS temp directory, then launch a new Opus Claude chat in Orca's chat UI, in bypass permissions mode, with a prompt to read it. Use when the user wants to hand off to a fresh Claude session in Orca.
user-invocable: true
disable-model-invocation: true
argument-hint: "What will the next session be used for?"
---

# handoff-orca

Write a handoff document with `/handoff`, then launch a new Claude Code agent in [Orca](https://github.com/stablyai/orca) that picks it up.

## Steps

### 1. Pick the model

Set `model` to `opus`. Use `sonnet` only if `$ARGUMENTS` names Sonnet. Do not ask. Claude Code resolves these aliases to the latest version.

### 2. Run `/handoff`

Invoke the `handoff` skill with the Skill tool. Pass `$ARGUMENTS` through unchanged.

Tell it to save the document in the OS temp directory: `$TMPDIR`, else `/tmp`. Never save it in the workspace.

### 3. Launch a new Claude Code agent

Resolve the saved file to an absolute path. Launch Claude Code in the current worktree with a prompt to read it.

Name the variable `doc_path`. Never name it `path`: in zsh, `path` is tied to `$PATH`, so assigning it makes `orca` and `jq` "command not found".

```bash
doc_path="<absolute path of the handoff doc>"
orca agent launch --agent claude --model "$model" --worktree active --surface chat \
  --prompt "Read $doc_path and continue the work it describes." --json
```

- **Orca CLI**: resolve it as the `orca-cli` skill says. On Linux outside an Orca terminal use `orca-ide`, never bare `orca`.
- **New checkout**: if the user asks for a separate worktree, use `orca worktree create --name <task-name> --no-parent --agent claude --model "$model" --surface chat --prompt "..." --json` instead. Its fields sit under `result.launch`; also report the new worktree id.
- **Surface**: always pass `--surface chat`, so the agent opens in Orca's chat UI, not a Claude Code terminal. Pass `--surface terminal` only if the user asks for a terminal. If `outcome.kind` comes back `terminal`, say the chat fell back and quote `receipt.detail`.
- **Permissions**: the new chat must run in bypass permissions mode. `orca agent launch` has no permission flag. Orca uses its saved permission choice for Claude; with none saved (`own`), the chat inherits `permissions.defaultMode` from `~/.claude/settings.json`. If the chat opens in another mode, tell the user to pick "Full access" (bypass permissions) in the chat composer's permission menu for Claude.

The handoff is done when `prompt.outcome` is `journaled` or `handed-to-terminal`. Do not wait for the new agent to finish.

If the launch fails, say so, print the doc path and stop. If the reply is lost, retry once with `--retry-launch <operationId>` from the error. Never retry as a fresh launch.

### 4. Hand back

If a `/goal` is active in this session, its Stop hook restarts you each time you end a turn, although the new chat now owns the work. Give the reply below, then call `AskUserQuestion` in the same turn: ask the user to press Esc and run `/goal clear`, and include the `/goal` line to paste in the new chat if they want to keep the goal.

Reply with the absolute path on the first line. Then give the agent handle from `outcome.handle` and the model, and say the new Claude chat is running in Orca's chat UI in bypass permissions mode.
