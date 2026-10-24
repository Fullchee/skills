# Thread state

One JSON file per question: `~/.local/state/devteam-threads/<channel_id>-<thread_ts>.json`. Before the draft is sent there is no `thread_ts`, so the file is `<channel_id>-draft-<draft_id>.json`; `read-devteam-answers` renames it.

```json
{
  "channel_id": "C…",
  "thread_ts": "1712345678.123456",
  "permalink": "https://….slack.com/archives/C…/p…",
  "draft_id": "Dr…",
  "question": "one sentence",
  "links": { "tickets": ["DEV-1"], "epics": ["DEV-2"], "prds": ["https://….atlassian.net/wiki/…"] },
  "last_ts": "1712349999.000100",
  "users": { "U123": "Alice" },
  "digest": ["Alice: use option B, ships in v2 (DEV-4557)"],
  "decisions": [{ "text": "Use option B", "by": "Alice", "ts": "…", "written_to": ["PRD", "DEV-4557"] }],
  "open": ["Who owns the migration?"]
}
```

- **`last_ts`:** ts of the newest message already read. The next run reads only after it.
- **`digest`:** one line per message batch, at most 10 lines. The next run reads the digest, never the old messages. Merge old lines when it grows past 10.
- **`decisions[].written_to`:** places already updated, so a rerun never writes twice.
- **`users`:** id to name, so each id is looked up once.
