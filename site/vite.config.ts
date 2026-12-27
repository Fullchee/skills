import { spawnSync } from "node:child_process";
import { resolve } from "node:path";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";
import { runOnChange } from "./scripts/run-on-change.ts";

const skillsDir = resolve(import.meta.dirname, "../skills");
const dataScripts = ["build-data.ts", "skills-data.ts"].map((file) => resolve(import.meta.dirname, "scripts", file));

// A subprocess because the data script needs Bun and Vite runs in Node.
// Sync so two rebuilds never write skills.json at once.
function rebuildSkillsData() {
  spawnSync("bun", ["run", "data"], { cwd: import.meta.dirname, stdio: "inherit" });
}

// Relative base: GitHub Pages serves the site under /skills/.
// The bundle holds every skill's full text, so it is larger than the default warning size.
export default defineConfig({
  base: "./",
  plugins: [react(), runOnChange([skillsDir, ...dataScripts], rebuildSkillsData)],
  build: { chunkSizeWarningLimit: 1500 },
});
