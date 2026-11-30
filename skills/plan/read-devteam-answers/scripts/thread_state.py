#!/usr/bin/env python3
"""State files for #devteam question threads, shared by research-before-asking-devteam and read-devteam-answers.

Usage:
  thread_state.py parse <permalink>
      # CHANNEL_ID=… and THREAD_TS=… lines; exit 2 on a link that is not a Slack message.
  thread_state.py create --question <Q> (--permalink <URL> | --channel <C> --draft-id <Dr>)
                         [--ticket <KEY>]... [--epic <KEY>]... [--prd <URL>]...
      # writes a new state file, prints STATE_FILE=…; exit 1 if it exists.
      # `--draft-json -` reads --channel/--draft-id from `slackcli messages draft --json` on stdin.
  thread_state.py find [<permalink>] [--first-line <TEXT>]
      # STATE_FILE=… on a hit. With a permalink and no <C>-<ts> file, adopts the
      # <C>-draft-<Dr>.json whose question matches the thread's first line (fetched when
      # --first-line is omitted): sets thread_ts and permalink, then renames it.
      # exit 3: several files, prints JSON [{file, question}]; exit 4: none, create one.
  thread_state.py read <state-file>
      # JSON {messages, users, newest_ts} of replies after last_ts, every page merged.
      # No new replies: {"messages": [], "status": "no new replies since <time>"}.
  thread_state.py save <state-file> < update.json
      # update.json: {newest_ts, digest, draft_id, users, decisions, open}, all optional.
      # last_ts moves to newest_ts; digest (a string) is appended, a list replaces it;
      # users merge; decisions merge by text (written_to unions); open replaces.
      # Prints DIGEST_LINES=n, and UNSENT_DRAFT_ID=… when the replaced draft is still unsent.

Every command takes --state-dir (default ~/.local/state/devteam-threads).
"""

import argparse
import json
import re
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

STATE_DIR = Path.home() / ".local/state/devteam-threads"
READ_FIELDS = "ts,user,text,reply_count"
DIGEST_LIMIT = 10
EXIT_BAD_LINK = 2
EXIT_SEVERAL = 3
EXIT_NONE = 4


class BadLinkError(ValueError):
    pass


def run(cmd: list[str]) -> str:
    return subprocess.run(cmd, check=True, capture_output=True, text=True).stdout


# --- pure functions ---------------------------------------------------------


def parse_permalink(link: str) -> tuple[str, str]:
    channel = re.search(r"/archives/(C[A-Z0-9]+)(?:/|$|\?)", link)
    if not channel:
        raise BadLinkError(f"no /archives/<C…>/ in {link!r}")
    query_ts = re.search(r"[?&]thread_ts=(\d+\.\d+)", link)
    if query_ts:
        return str(channel.group(1)), str(query_ts.group(1))
    p_ts = re.search(r"/p(\d{10})(\d{6})(?:$|[/?#])", link)
    if not p_ts:
        raise BadLinkError(f"no thread_ts= or p<16 digits> in {link!r}")
    return str(channel.group(1)), f"{p_ts.group(1)}.{p_ts.group(2)}"


def normalize(text: str) -> str:
    return " ".join(re.sub(r"[*_~`>]", "", text).lower().split())


def question_matches(question: str, first_line: str) -> bool:
    q, line = normalize(question), normalize(first_line)
    return bool(q) and bool(line) and (q in line or line in q)


def new_state(  # noqa: PLR0913 -- one argument per state-file field
    *,
    channel_id: str,
    question: str,
    links: dict[str, Any],
    thread_ts: str = "",
    permalink: str = "",
    draft_id: str = "",
) -> dict[str, Any]:
    return {
        "channel_id": channel_id,
        "thread_ts": thread_ts,
        "permalink": permalink,
        "draft_id": draft_id,
        "question": question,
        "links": links,
        "last_ts": "",
        "users": {},
        "digest": [],
        "decisions": [],
        "open": [],
    }


def state_name(state: dict[str, Any]) -> str:
    if state["thread_ts"]:
        return f"{state['channel_id']}-{state['thread_ts']}.json"
    return f"{state['channel_id']}-draft-{state['draft_id']}.json"


def merge_pages(pages: list[dict[str, Any]]) -> dict[str, Any]:
    messages: dict[str, dict[str, Any]] = {}
    users: dict[str, str] = {}
    for page in pages:
        for message in page.get("messages", []):
            messages[message["ts"]] = message
        for user in page.get("users", []):
            users[user["id"]] = user.get("real_name") or user.get("name") or user["id"]
    ordered = sorted(messages.values(), key=lambda m: float(m["ts"]))
    return {
        "messages": ordered,
        "users": users,
        "newest_ts": ordered[-1]["ts"] if ordered else "",
    }


def format_ts(ts: str) -> str:
    if not ts:
        return "the question was sent"
    return datetime.fromtimestamp(float(ts), tz=UTC).astimezone().strftime("%Y-%m-%d %H:%M")


def apply_update(state: dict[str, Any], update: dict[str, Any]) -> tuple[dict[str, Any], str]:
    """Return the new state and the draft_id it replaced ("" if none)."""
    state = json.loads(json.dumps(state))
    newest = update.get("newest_ts", "")
    if newest and (not state["last_ts"] or float(newest) > float(state["last_ts"])):
        state["last_ts"] = newest
    digest = update.get("digest")
    if isinstance(digest, list):
        state["digest"] = digest
    elif isinstance(digest, str) and digest:
        state["digest"].append(digest)
    state["users"].update(update.get("users", {}))
    by_text = {d["text"]: d for d in state["decisions"]}
    for decision in update.get("decisions", []):
        old = by_text.get(decision["text"])
        if old is None:
            added = {"written_to": [], **decision}
            state["decisions"].append(added)
            by_text[added["text"]] = added
            continue
        written = old.get("written_to", []) + [
            w for w in decision.get("written_to", []) if w not in old.get("written_to", [])
        ]
        old.update(decision)
        old["written_to"] = written
    if "open" in update:
        state["open"] = update["open"]
    replaced = ""
    new_draft = update.get("draft_id", "")
    if new_draft:
        if state["draft_id"] and state["draft_id"] != new_draft:
            replaced = state["draft_id"]
        state["draft_id"] = new_draft
    return state, replaced


# --- I/O --------------------------------------------------------------------


def load(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text())


def dump(path: Path, state: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n")


def read_page(channel: str, thread_ts: str, oldest: str, extra: list[str]) -> dict[str, Any]:
    cmd = ["slackcli", "conversations", "read", channel, f"--thread-ts={thread_ts}"]
    if oldest:
        cmd.append(f"--oldest={oldest}")
    return json.loads(run(cmd + extra + ["--json", f"--fields={READ_FIELDS}"]))


def read_new(state: dict[str, Any]) -> dict[str, Any]:
    pages, oldest = [], state["last_ts"]
    while True:
        page = read_page(state["channel_id"], state["thread_ts"], oldest, ["--exclude-self"])
        pages.append(page)
        next_oldest = page.get("next_oldest") or ""
        # Stop if Slack reports more but the cursor does not move, or the loop never ends.
        if not page.get("has_more") or not next_oldest or next_oldest == oldest:
            break
        oldest = next_oldest
    merged = merge_pages(pages)
    if not merged["messages"]:
        return {"messages": [], "status": f"no new replies since {format_ts(state['last_ts'])}"}
    return merged


def thread_first_line(channel: str, thread_ts: str) -> str:
    page = read_page(channel, thread_ts, "", ["--limit=1"])
    messages = page.get("messages", [])
    text = str(messages[0].get("text") or "") if messages else ""
    return text.splitlines()[0] if text else ""


def unsent_draft_ids() -> set[str]:
    out = json.loads(run(["slackcli", "messages", "list-drafts", "--json", "--fields=draft_id"]))
    return {d["draft_id"] for d in out.get("drafts", [])}


def several(files: list[Path]) -> tuple[int, str]:
    listing = [{"file": str(f), "question": load(f).get("question", "")} for f in files]
    return EXIT_SEVERAL, json.dumps(listing, indent=2, ensure_ascii=False)


def find_without_permalink(state_dir: Path) -> tuple[int, str]:
    files = sorted(state_dir.glob("*.json")) if state_dir.is_dir() else []
    if len(files) == 1:
        return 0, f"STATE_FILE={files[0]}"
    if not files:
        return EXIT_NONE, "NO_STATE_FILE: create one"
    return several(files)


def find(state_dir: Path, permalink: str, first_line: str) -> tuple[int, str]:
    if not permalink:
        return find_without_permalink(state_dir)
    channel, thread_ts = parse_permalink(permalink)
    exact = state_dir / f"{channel}-{thread_ts}.json"
    if exact.exists():
        return 0, f"STATE_FILE={exact}"
    drafts = sorted(state_dir.glob(f"{channel}-draft-*.json")) if state_dir.is_dir() else []
    if not drafts:
        return EXIT_NONE, "NO_STATE_FILE: create one"
    first_line = first_line or thread_first_line(channel, thread_ts)
    hits = [f for f in drafts if question_matches(load(f).get("question", ""), first_line)]
    if not hits:
        return EXIT_NONE, f"NO_STATE_FILE: no draft question matches {first_line!r}; create one"
    if len(hits) > 1:
        return several(hits)
    state = load(hits[0])
    state["thread_ts"], state["permalink"] = thread_ts, permalink
    dump(exact, state)
    hits[0].unlink()
    return 0, f"STATE_FILE={exact}"


# --- CLI --------------------------------------------------------------------


def cmd_parse(args: argparse.Namespace) -> int:
    channel, thread_ts = parse_permalink(args.permalink)
    print(f"CHANNEL_ID={channel}\nTHREAD_TS={thread_ts}")
    return 0


def cmd_create(args: argparse.Namespace) -> int:
    links = {"tickets": args.ticket, "epics": args.epic, "prds": args.prd}
    if args.permalink:
        channel, thread_ts = parse_permalink(args.permalink)
        state = new_state(
            channel_id=channel, question=args.question, links=links, thread_ts=thread_ts, permalink=args.permalink
        )
    else:
        channel, draft_id = args.channel, args.draft_id
        if args.draft_json:
            draft = json.load(sys.stdin)
            channel, draft_id = draft["channel_id"], draft["draft_id"]
        if not channel or not draft_id:
            print("error: give --permalink, --channel and --draft-id, or --draft-json -", file=sys.stderr)
            return 1
        state = new_state(channel_id=channel, question=args.question, links=links, draft_id=draft_id)
    path = args.state_dir / state_name(state)
    if path.exists():
        print(f"error: {path} exists", file=sys.stderr)
        return 1
    dump(path, state)
    print(f"STATE_FILE={path}")
    return 0


def cmd_find(args: argparse.Namespace) -> int:
    code, out = find(args.state_dir, args.permalink or "", args.first_line or "")
    print(out)
    return code


def cmd_read(args: argparse.Namespace) -> int:
    print(json.dumps(read_new(load(args.state_file)), indent=2, ensure_ascii=False))
    return 0


def cmd_save(args: argparse.Namespace) -> int:
    state, replaced = apply_update(load(args.state_file), json.load(sys.stdin))
    dump(args.state_file, state)
    print(f"DIGEST_LINES={len(state['digest'])}")
    if len(state["digest"]) > DIGEST_LIMIT:
        print(f"DIGEST_OVER_LIMIT: merge old lines and save a digest list of {DIGEST_LIMIT} or fewer")
    if replaced and replaced in unsent_draft_ids():
        print(f"UNSENT_DRAFT_ID={replaced}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--state-dir", type=Path, default=STATE_DIR)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("parse", parents=[common])
    p.add_argument("permalink")
    p.set_defaults(func=cmd_parse)

    p = sub.add_parser("create", parents=[common])
    p.add_argument("--question", required=True)
    p.add_argument("--permalink")
    p.add_argument("--channel")
    p.add_argument("--draft-id")
    p.add_argument("--draft-json", choices=["-"])
    for name in ("ticket", "epic", "prd"):
        p.add_argument(f"--{name}", action="append", default=[])
    p.set_defaults(func=cmd_create)

    p = sub.add_parser("find", parents=[common])
    p.add_argument("permalink", nargs="?")
    p.add_argument("--first-line")
    p.set_defaults(func=cmd_find)

    for name, func in (("read", cmd_read), ("save", cmd_save)):
        p = sub.add_parser(name, parents=[common])
        p.add_argument("state_file", type=Path)
        p.set_defaults(func=func)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return cast("int", args.func(args))
    except BadLinkError as err:
        print(f"error: {err}", file=sys.stderr)
        return EXIT_BAD_LINK


if __name__ == "__main__":
    sys.exit(main())
