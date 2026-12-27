import { expect, test } from "bun:test";
import { mkdir, mkdtemp, realpath, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { createServer } from "vite";
import { runOnChange } from "./run-on-change";

test("runs when a file is added to a watched folder outside the site root", async () => {
  const dir = await realpath(await mkdtemp(join(tmpdir(), "run-on-change-")));
  const root = join(dir, "site");
  const skills = join(dir, "skills");
  await mkdir(root);
  await mkdir(skills);

  let runs = 0;
  const server = await createServer({
    root,
    configFile: false,
    logLevel: "silent",
    server: { middlewareMode: true, ws: false },
    plugins: [runOnChange([skills], () => runs++)],
  });
  try {
    await Bun.sleep(300);
    await mkdir(join(skills, "new-skill"));
    await writeFile(join(skills, "new-skill", "SKILL.md"), "# New");
    for (let waited = 0; runs === 0 && waited < 3000; waited += 50) await Bun.sleep(50);
    expect(runs).toBeGreaterThan(0);
  } finally {
    await server.close();
    await rm(dir, { recursive: true });
  }
});
