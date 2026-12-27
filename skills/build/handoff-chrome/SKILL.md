---
name: handoff-chrome
description: Run /handoff, then launch a new Opus Claude chat in Orca's chat UI with Claude in Chrome turned on (the chat version of `claude --model opus --chrome`), with a prompt to read the handoff document.
user-invocable: true
disable-model-invocation: true
argument-hint: "What will the next session do in the browser?"
---

# handoff-chrome

Hand off to a new Claude chat in Orca that can control the user's Chrome.

## Steps

### 1. Check that new chats get Chrome

`orca agent launch` has no `--chrome` flag. Orca adds `--chrome` to a Claude chat only when Claude's "Enabled by default" Chrome setting is on:

```bash
jq -r '.claudeInChromeDefaultEnabled // false' "${CLAUDE_CONFIG_DIR:-$HOME}/.claude.json"
```

If it prints `false`, stop before writing the document. Tell the user to run `claude` in a terminal, type `/chrome`, turn on "Enabled by default", then rerun `/handoff-chrome`. Leave the setting to the user: it turns Chrome on for every Claude session.

### 2. Hand off

Read [`../handoff-orca/SKILL.md`](../handoff-orca/SKILL.md) and follow all its steps, with these changes:

- **Model**: always `opus`.
- **Document**: tell `/handoff` that the next session uses Claude in Chrome. Include the URLs to open, the state of each page and which account is signed in.
- **Prompt**: use `Read $doc_path and continue the work it describes. Use the Claude in Chrome tools (mcp__claude-in-chrome__*) for browser work. If you have none, say so and stop.`

When you hand back, add that the chat has Claude in Chrome turned on.
