# Contributing

Run the setup script once per clone or worktree. It installs missing tools with Homebrew, the Python and site dependencies, and the [lefthook](https://github.com/evilmartians/lefthook) pre-commit hook.

```bash
scripts/setup.sh
```

The hook keeps `.claude-plugin/marketplace.json` and the README table listing every skill in `skills/` (any directory with a `SKILL.md`).

A plugin for some repos only goes in `plugins/<name>/skills/<skill>/`, with its own entry in `marketplace.json`. The hook ignores it, because Claude Code finds those skills without a list.

The hook runs `scripts/check_plugin_skills.py` whenever a skill, `marketplace.json`, or the README is staged. On drift it prompts you in the terminal — add the skill, drop the stale entry, confirm a move — then rewrites both files and stages them into the commit you were already making.

Answer `n` to any prompt and the commit fails instead, so nothing is edited behind your back.

```bash
uv run scripts/check_plugin_skills.py          # same prompts, outside a commit
uv run scripts/check_plugin_skills.py --check  # report only, never prompts (CI)
```

Without a terminal it falls back to `--check`, so it still fails loudly in CI rather than hanging.
