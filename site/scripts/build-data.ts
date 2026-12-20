import { readdir } from "node:fs/promises";
import { join, relative, resolve } from "node:path";
import { buildSkills, PHASES, type Phase, type SkillSource } from "./skills-data";

const repoRoot = resolve(import.meta.dir, "../..");
const outFile = resolve(import.meta.dir, "../src/skills.json");

async function listFiles(dir: string): Promise<string[]> {
  const entries = await readdir(dir, { recursive: true, withFileTypes: true });
  return entries
    .filter((entry) => entry.isFile())
    .map((entry) => relative(dir, join(entry.parentPath, entry.name)))
    .filter((file) => file !== "SKILL.md" && !file.includes("__pycache__"))
    .sort();
}

const sources: SkillSource[] = [];
for await (const path of new Bun.Glob("skills/*/*/SKILL.md").scan(repoRoot)) {
  const [, phase, name] = path.split("/");
  if (!PHASES.includes(phase as Phase)) throw new Error(`Unknown phase folder: ${phase}`);
  const dir = join(repoRoot, "skills", phase, name);
  sources.push({
    phase: phase as Phase,
    name,
    source: await Bun.file(join(repoRoot, path)).text(),
    files: await listFiles(dir),
  });
}

const skills = buildSkills(sources);
await Bun.write(outFile, JSON.stringify(skills));
console.log(`Wrote ${skills.length} skills to ${relative(repoRoot, outFile)}`);
