### Run the scenarios yourself

Paste the prompt below into Claude Code, opened in your `watrhub-django` checkout on this PR's branch (`{{BRANCH}}`). The zip is attached to the Jira ticket ([{{TICKET}}-playwright.zip]({{ZIP_LINK}})).

```text
{{PROMPT}}
```

Or by hand:

```bash
cd app/frontend/app
unzip -o ~/Downloads/{{TICKET}}-playwright.zip   # creates tests/pr/
tests/pr/setup.sh {{TICKET}}                     # preflight + writes stack.json and playwright.config.ts
tests/pr/run.sh {{TICKET}} --ui
```

`tests/pr/` is git-excluded by `setup.sh`, so nothing shows up in `git status`.
