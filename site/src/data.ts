import type { Phase, Skill } from "../scripts/skills-data";
import skillsJson from "./skills.json";

export type { Phase, Skill };
export { PHASES, REPO_URL } from "../scripts/skills-data";

export const skills = skillsJson as Skill[];
export const skillsByName = new Map(skills.map((skill) => [skill.name, skill]));

export const PHASE_INFO: Record<Phase, { label: string; blurb: string }> = {
  plan: { label: "Plan", blurb: "Shape the work before code" },
  build: { label: "Build", blurb: "Write and design the code" },
  verify: { label: "Verify", blurb: "Prove the change works" },
  review: { label: "Review", blurb: "Check and explain the change" },
  ship: { label: "Ship", blurb: "Open, sync and merge the PR" },
  meta: { label: "Meta", blurb: "Improve the skills themselves" },
};
