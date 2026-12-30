# Security pass

One read-only diff review with the `security-audit` skill from Cloudflare. It reports only weaknesses that the change brings.

## When to run

Run it when all of these hold. Otherwise skip it and give the reason in the report's `Security:` line.

- A skill named `security-audit` is in the list of available skills, with any plugin prefix.
- The target is a PR, a branch or `local`. Files/dirs have no diff.
- The diff touches at least one of these:
  - Sign-in, sessions, permissions, tenant or owner checks.
  - Data from outside: requests, webhooks, uploads, messages, or text that goes into an LLM prompt.
  - A query, shell command, file path, URL fetch, template, HTML or deserializer built from a variable.
  - Secrets, tokens, cryptography, cookies, CORS or security headers.
  - CI workflows, deploy or cloud configuration, install scripts, or a dependency from a new source.

## Steps

1. Load the skill with the Skill tool and use its **diff review mode** only. Never start its full audit: that starts dozens of agents and costs money. `$AUDIT_DIR` is the base directory the skill prints.
2. Make `$OUT` with `mktemp -d`, outside the repo. Run this in the checkout that holds the target's head:

   ```bash
   node "$AUDIT_DIR/diff-review/build-packet.cjs" --base origin/<base> --head HEAD \
     --out "$OUT/review-packet.md" --meta "$OUT/review-meta.json"
   ```

   For `local`, use `--base HEAD --head WORKTREE`. Exit 10 means nothing to review: return no findings and say so.
3. Read `$OUT/review-packet.md` in full and do the review it describes yourself. Only read and search files. Never run the target's code. Write the JSON reply to `$OUT/review-output.txt`: it is the one file you write, although the packet says to write none.
4. Check the reply:

   ```bash
   node "$AUDIT_DIR/diff-review/gate.cjs" --input "$OUT/review-output.txt" --meta "$OUT/review-meta.json" \
     --repo . --json "$OUT/review-result.json"
   ```

   | Exit | Meaning |
   |---|---|
   | 0, 1 | The review ran. 1 means a finding blocks |
   | 2 | The review did not run. Fix the JSON and run the gate once more. If it fails again, return `failed` with the error, never "no findings" |
   | 4 | The packet did not hold the whole diff. Return the findings and `partial` with the files it left out |

5. Return the status and each finding in `review-result.json`, from both `findings` and `hidden`: the gate hides low findings that it is less sure of. For each, give the file, line, severity, attacker, path, missing control, impact and fix.

## Merging

- Findings go in Bugs with Type `Security`. `critical` and `high` become `High`. The other levels keep their name.
- "What's wrong" is the missing control, "Why it's wrong" is the attacker and the impact, and "How to reproduce" is the path.
- When the Bugs pass reports the same weakness, keep one row with the higher severity.
