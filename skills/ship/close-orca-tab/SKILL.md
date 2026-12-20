---
name: close-orca-tab
description: End the session by closing the Orca terminal tab Claude runs in, once the work is finished and pushed. Use when the user says to close the tab, close the session or exit when done, or ends a prompt with /close-orca-tab.
user-invocable: true
---

# close-orca-tab

Close this session's Orca terminal tab as the very last action. Closing the tab kills this session, so nothing runs after it.

## Steps

### 1. Wait until the work is done

If the user gave a task in the same prompt, finish it first. If any of these is true, report it and stop. Do not close the tab:

- **Open question**: you need an answer or a decision from the user.
- **Failed step**: a test, check, commit or push failed.
- **Unpushed work**: `git status` shows changes you made that are not committed, or `git log origin/main..HEAD` lists your commits.
- **Background work**: a subagent, workflow or background command you started is still running.

### 2. Find this terminal

```bash
echo "${ORCA_TERMINAL_HANDLE:-}"
```

If it prints nothing, the session is not in an Orca terminal (for example, an Orca chat tab or a plain terminal). Say the tab cannot be closed from here and stop. Orca has no command to close a chat tab.

### 3. Write the final summary

Write the summary for this session now, in the same reply as step 4. The user reads it in Orca's agent history after the tab closes.

### 4. Close the tab

Run this as the last tool call of the session:

```bash
orca terminal close --terminal "$ORCA_TERMINAL_HANDLE" --tab --json
```

- **Orca CLI**: resolve it as the `orca-cli` skill says. On Linux outside an Orca terminal, use `orca-ide`.
- **No result**: the call does not return, because the session ends with the tab. That is success.
- **Error**: if the command prints an error, quote it to the user and leave the tab open.
