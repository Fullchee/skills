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

Tell it to save the document in the OS temp directory: `$TMPDIR`, else `/tmp`. Never save it in the workspace.

### 2. Open Zed and copy the path

Resolve the saved file to an absolute path, then run:

```bash
$SKILL_DIR/scripts/open-zed.sh "$doc_path"
```

`$SKILL_DIR` is this skill's base directory. Name the variable `doc_path`, never `path`: in zsh, `path` is tied to `$PATH`.

It prints the path on the first line, then `OPENED=` and `COPIED=`. Each is `yes`, or `no` with the reason. A `no` never stops it.

Zed focuses the agent panel and starts a new thread with the prompt in the message box. It does not send the prompt: the user presses Enter. The URL does not select an agent, so the thread uses the agent Zed picks by default.

### 3. Hand back

Reply with the absolute path on the first line. Then tell the user to press Enter in the new Zed thread, and that the path is on the clipboard. For each `no`, say what failed instead.
