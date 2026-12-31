from __future__ import annotations

import json
from typing import TYPE_CHECKING

import pytest

from tests.script_loader import load_script

if TYPE_CHECKING:
    from pathlib import Path

sc = load_script("workflows/scripts/skill_cost.py")


def prompt(text: str) -> dict[str, object]:
    return {"type": "user", "timestamp": "2026-12-01T10:00:00Z", "message": {"content": text}}


def reply(msg_id: str, tokens: int) -> dict[str, object]:
    usage = {"input_tokens": tokens, "cache_creation_input_tokens": 0, "output_tokens": 0, "cache_read_input_tokens": 9}
    return {"type": "assistant", "message": {"id": msg_id, "content": [], "usage": usage}}


def write(path: Path, entries: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(e, separators=(",", ":")) + "\n" for e in entries))


def test_marked_agents_group_by_the_text_after_the_marker_one_run_per_agent(tmp_path: Path) -> None:
    run = tmp_path / ".claude" / "projects" / "p" / "s" / "subagents" / "workflows" / "wf_1"
    write(run / "agent-1.jsonl", [prompt("EVAL-RUN t1/research/with rep1\nDo it."), reply("a", 10)])
    write(run / "agent-2.jsonl", [prompt("EVAL-RUN t1/research/without rep1\nDo it."), reply("b", 4)])
    write(run / "agent-3.jsonl", [prompt("EVAL-RUN t1/research/with rep2\nAgain."), reply("c", 2)])
    write(run / "agent-4.jsonl", [prompt("EVAL-RUN t0/research/with"), reply("d", 99)])
    write(run / "agent-5.jsonl", [prompt("not an eval"), reply("e", 99)])

    groups = sc.marked_runs(sc.workflow_agents(tmp_path), "EVAL-RUN t1/")

    assert {name: [u.tokens for u in usages] for name, usages in groups.items()} == {
        "research/with": [10, 2],
        "research/without": [4],
    }


def test_a_marked_prompt_counts_after_a_relayed_user_request(tmp_path: Path) -> None:
    path = tmp_path / "agent-1.jsonl"
    write(path, [prompt("The user asked: run the evals"), prompt("EVAL-RUN t1/research/with rep1"), reply("a", 10)])

    assert list(sc.marked_runs([path], "EVAL-RUN t1/")) == ["research/with"]


def test_the_agent_that_runs_the_cost_script_does_not_count(tmp_path: Path) -> None:
    path = tmp_path / "agent-1.jsonl"
    write(path, [prompt('Run `skill_cost.py --marker "EVAL-RUN t1/"`.'), reply("a", 10)])

    assert sc.marked_runs([path], "EVAL-RUN t1/") == {}


def test_summarize_reports_runs_medians_and_totals_most_expensive_first() -> None:
    def usage(tokens: int) -> object:
        u = sc.Usage()
        u.add_message({"model": "claude-opus-5-5", "usage": {"input_tokens": tokens}})
        return u

    rows = sc.summarize(
        {"cheap": [usage(1_000_000)], "dear": [usage(1_000_000), usage(3_000_000)], "empty": [usage(0)]}
    )

    assert rows == [
        {"name": "dear", "runs": 2, "median_tokens": 2_000_000, "median_dollars": 8.0, "total_dollars": 16.0},
        {"name": "cheap", "runs": 1, "median_tokens": 1_000_000, "median_dollars": 4.0, "total_dollars": 4.0},
    ]


@pytest.mark.parametrize("model", ["claude-sonnet-5-5", "claude-sonnet-5-6"])
def test_dollars_price_each_kind_of_token_by_model(model: str) -> None:
    usage = sc.Usage()
    usage.add_message(
        {
            "model": model,
            "usage": {
                "input_tokens": 1_000_000,
                "cache_creation_input_tokens": 3_000_000,
                "cache_creation": {"ephemeral_1h_input_tokens": 1_000_000},
                "cache_read_input_tokens": 10_000_000,
                "output_tokens": 1_000_000,
            },
        }
    )

    # $2 input + 2M x $2.50 (5-minute writes) + 1M x $4 (1-hour writes) + 10M x $0.10 reads + $10 output.
    assert usage.dollars == pytest.approx(2 + 5 + 4 + 1 + 10)
    assert usage.tokens == 5_000_000


def test_a_repeated_message_id_counts_once() -> None:
    line = {"type": "assistant", "message": {"id": "m", "usage": {"input_tokens": 5}}}

    assert sc.read_usage([line, line]).tokens == 5
