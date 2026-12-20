import { useState } from "react";
import { PHASE_INFO, PHASES, skills, type Skill } from "./data";

const COL_W = 240;
const NODE_W = 214;
const NODE_H = 34;
const ROW_H = 46;
const TOP = 56;

interface Box {
  x: number;
  y: number;
  col: number;
}

function layout(): Map<string, Box> {
  const boxes = new Map<string, Box>();
  PHASES.forEach((phase, col) => {
    skills
      .filter((skill) => skill.phase === phase)
      .forEach((skill, row) => boxes.set(skill.name, { x: 12 + col * COL_W, y: TOP + row * ROW_H, col }));
  });
  return boxes;
}

const boxes = layout();
const height = Math.max(...[...boxes.values()].map((box) => box.y)) + NODE_H + 16;
const width = 12 + PHASES.length * COL_W;

function edgePath(from: Box, to: Box): string {
  const fy = from.y + NODE_H / 2;
  const ty = to.y + NODE_H / 2;
  if (from.col === to.col) {
    const x = from.x + NODE_W;
    const bulge = 30 + Math.abs(ty - fy) / 6;
    return `M${x},${fy} C${x + bulge},${fy} ${x + bulge},${ty} ${x},${ty}`;
  }
  const forward = to.col > from.col;
  const fx = forward ? from.x + NODE_W : from.x;
  const tx = forward ? to.x : to.x + NODE_W;
  const pull = Math.max(40, Math.abs(tx - fx) / 2);
  const c1 = forward ? fx + pull : fx - pull;
  const c2 = forward ? tx - pull : tx + pull;
  return `M${fx},${fy} C${c1},${fy} ${c2},${ty} ${tx},${ty}`;
}

function neighbours(skill: Skill): Set<string> {
  return new Set([skill.name, ...skill.uses, ...skill.usedBy]);
}

function SkillMap() {
  const [active, setActive] = useState<string | null>(null);
  const focus = active;
  const near = focus ? neighbours(skills.find((s) => s.name === focus)!) : null;

  return (
    <div className="mapwrap">
      <svg id="map" className={focus ? "focus" : undefined} viewBox={`0 0 ${width} ${height}`} role="img"
        aria-label="Map of which skills mention which other skills">
        <defs>
          <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
            <path d="M0,0 L10,5 L0,10 z" fill="currentColor" />
          </marker>
        </defs>
        {PHASES.map((phase, col) => (
          <text key={phase} className="colhead" x={12 + col * COL_W} y={28} style={{ fill: `var(--${phase})` }}>
            {PHASE_INFO[phase].label}
          </text>
        ))}
        {skills.flatMap((skill) =>
          skill.uses.map((used) => {
            const hot = focus !== null && (skill.name === focus || used === focus);
            return (
              <path key={`${skill.name}>${used}`} className={hot ? "edge hot" : "edge"}
                d={edgePath(boxes.get(skill.name)!, boxes.get(used)!)} markerEnd="url(#arrow)" />
            );
          }),
        )}
        {skills.map((skill) => {
          const box = boxes.get(skill.name)!;
          const classes = ["node", near?.has(skill.name) ? "near" : ""].join(" ");
          return (
            <a key={skill.name} href={`#/skill/${skill.name}`} className={classes}
              onMouseEnter={() => setActive(skill.name)} onMouseLeave={() => setActive(null)}
              onFocus={() => setActive(skill.name)} onBlur={() => setActive(null)}>
              <title>{`${skill.name}: mentions ${skill.uses.length}, mentioned by ${skill.usedBy.length}`}</title>
              <rect x={box.x} y={box.y} width={NODE_W} height={NODE_H} rx={8}
                style={{ stroke: `var(--${skill.phase})`, fill: `color-mix(in srgb, var(--${skill.phase}) 14%, var(--bg))` }} />
              <text x={box.x + 10} y={box.y + NODE_H / 2 + 5}>{skill.name}</text>
            </a>
          );
        })}
      </svg>
    </div>
  );
}

export function MapPage() {
  return (
    <>
      <h1>Skill map</h1>
      <p className="lede">
        An arrow means one skill's instructions name another, so the agent reads or runs it. Hover or tab to a
        skill to light up its links. Select it to open its page.
      </p>
      <SkillMap />
    </>
  );
}
