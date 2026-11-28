---
name: research-before-asking-devteam
description: "Search Jira tickets, epics and Confluence PRDs for an answer to a dev-team question, and if none exists, draft the question for #devteam in Slack. Use when the user or an agent has a question for the dev team, asks \"is this already answered?\", or is blocked on a decision another developer owns."
model: opus
user-invocable: true
argument-hint: "<question>"
---

# Research before asking #devteam

Check whether Jira or Confluence already answers `$ARGUMENTS`. If not, draft the question in #devteam with the context a reader needs to answer it in one reply. The human sends the draft, whether a human or an agent ran this skill.

`$SKILL_DIR` is this skill's base directory; prefix every script path with it, since commands run from the user's repo. State lives in a file per question: format in [state.md](state.md). Every Slack call goes through the `slackcli` skill's checks (installed, authenticated, browser profile: drafts need it).

## Steps

### 1. Search for an answer

Run all three, in parallel, with 2–3 keyword sets from the question (subject, area, ticket keys it names):

- **Tickets:** `searchJiraIssuesUsingJql` on `project = DEV AND text ~ "<kw>"`, open and closed. Read the hits with `bash $SKILL_DIR/../jira/scripts/jira.sh view <TICKET>`.
- **Epics:** same search with `issuetype = Epic`. Read each hit with `bash $SKILL_DIR/../jira/scripts/jira.sh epic <EPIC>`.
- **PRDs:** `searchConfluence` for the keywords, then `getConfluenceContent` on the best 3 pages.

Done when every hit's title was scanned and each plausible hit was read.

### 2. Decide

- **Answered:** quote the answer with its link and stop. Do not draft.
- **Partly answered:** keep the known part for step 3 and ask only the gap.
- **Not answered:** go to step 3.

### 3. Draft the message

Slack mrkdwn, no headings, no `[text](url)`. Under 12 lines:

1. **Question:** one sentence, first line.
2. **Context:** what you looked at and the link to each ticket, epic and PRD, with what it says and where it stops. Tell readers what is already known so nobody repeats it.
3. **Options:** if you can see two or more answers, list them with the trade-off; the reader replies with a letter.
4. **Needed by:** the ticket or date that waits on the answer, if known.

Show the draft to the user and apply their edits.

### 4. Create the draft and save state

```bash
slackcli messages draft --recipient-id="#devteam" --message-file - --json <<'MSG' |
…
MSG
  python3 $SKILL_DIR/../read-devteam-answers/scripts/thread_state.py create --draft-json - --question "<question line>" \
    [--ticket <KEY>]... [--epic <KEY>]... [--prd <URL>]...
```

It writes the state file with `draft_id`, `channel_id`, the question, the links from step 1 and `thread_ts` empty, and prints `STATE_FILE=<path>`. Slack gives a draft no timestamp, so the thread link appears only after the human sends it.

Done when `draft_id` is in the state file. Tell the human: open Slack, send the draft, then run `/read-devteam-answers <permalink of the sent message>`.
