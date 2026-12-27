"""Runs a workflow script in node with canned agent answers."""

import json
import subprocess
lazy from pathlib import Path

# Replays canned agent answers by the longest matching label prefix, then prints the workflow's return value.
HARNESS = """
const answers = __ANSWERS__;
const calls = [];
const agent = async (prompt, { label }) => {
  calls.push({ label, prompt });
  const key = Object.keys(answers).sort((a, b) => b.length - a.length).find((k) => label.startsWith(k));
  return answers[key];
};
const pipeline = (items, ...stages) =>
  Promise.all(
    items.map(async (item) => {
      let value = item;
      for (const stage of stages) value = await stage(value, item);
      return value;
    }),
  );
const phase = () => {};
const log = () => {};
const args = __ARGS__;
(async () => {
__BODY__
})().then((report) => console.log(JSON.stringify({ report, calls })));
"""


def run_script(script: Path, tmp_path: Path, answers: dict[str, object], args: dict[str, object]) -> object:
    body = script.read_text().replace("export const meta", "const meta", 1)
    harness = tmp_path / "harness.js"
    harness.write_text(
        HARNESS.replace("__ANSWERS__", json.dumps(answers))
        .replace("__ARGS__", json.dumps(args))
        .replace("__BODY__", body)
    )

    result = subprocess.run(["node", harness], capture_output=True, text=True, check=False)

    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)
