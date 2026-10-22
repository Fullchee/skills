---
name: handoff-zed
description: Run /handoff to write a handoff document to the OS temp directory, then open a new Zed agent thread pre-filled with a prompt to read it, and copy its absolute path to the clipboard. Use when the user wants to hand off to a fresh session in Zed.
user-invocable: true
disable-model-invocation: true
argument-hint: "What will the next session be used for?"
---

# handoff-zed

Write a handoff document with `/handoff`, then open a new Zed agent thread that picks it up.

## Steps

### 1. Run `/handoff`

Invoke the `handoff` skill with the Skill tool. Pass `$ARGUMENTS` through unchanged.

If the Skill tool refuses (`handoff` sets `disable-model-invocation`), read `~/.claude/skills/handoff/SKILL.md` and follow it directly.

Tell it to save the document in the OS temp directory: `$TMPDIR`, else `/tmp`. Never save it in the workspace.

### 2. Open a new Zed agent thread

Resolve the saved file to an absolute path. Open a `zed://agent` URL with a URL-encoded prompt.

Name the variable `doc_path`. Never name it `path`: in zsh, `path` is tied to `$PATH`, so assigning it makes `jq`, `open` and `pbcopy` "command not found". Use the same name in step 3.

```bash
prompt="Read $doc_path and continue the work it describes."
url="zed://agent?prompt=$(jq -rn --arg p "$prompt" '$p | @uri')"
open "$url"        # macOS
xdg-open "$url"    # Linux
```

Zed focuses the agent panel and starts a new thread with the prompt in the message box. It does not send the prompt — the user presses Enter. The URL does not select an agent, so the thread uses the agent Zed picks by default.

If the open command fails, say so and continue.

### 3. Copy the absolute path

Copy the path as a fallback, without a trailing newline:

| OS | Command |
| --- | --- |
| macOS | `printf %s "$doc_path" \| pbcopy` |
| Linux (Wayland) | `printf %s "$doc_path" \| wl-copy` |
| Linux (X11) | `printf %s "$doc_path" \| xclip -selection clipboard` |

Verify on macOS with `pbpaste`. If no clipboard tool exists, say so and print the path.

### 4. Hand back

Reply with the absolute path on the first line. Then tell the user to press Enter in the new Zed thread, and that the path is on the clipboard.
