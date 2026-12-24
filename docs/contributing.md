# Contributing

Install the [lefthook](https://github.com/evilmartians/lefthook) pre-commit hook. It keeps `.claude-plugin/marketplace.json` and the README table listing every skill (any directory with a `SKILL.md`).

```bash
brew install lefthook   # or: mise use -g lefthook
lefthook install        # writes .git/hooks/pre-commit
```

The hook runs `scripts/check_plugin_skills.py` whenever a skill, `marketplace.json`, or the README is staged. On drift it prompts you in the terminal — add the skill, drop the stale entry, confirm a move — then rewrites both files and stages them into the commit you were already making. A new group also gets a plugin entry and a `/plugin install` line.

Answer `n` to any prompt and the commit fails instead, so nothing is edited behind your back.

```bash
uv run scripts/check_plugin_skills.py          # same prompts, outside a commit
uv run scripts/check_plugin_skills.py --check  # report only, never prompts (CI)
```

Without a terminal it falls back to `--check`, so it still fails loudly in CI rather than hanging.
