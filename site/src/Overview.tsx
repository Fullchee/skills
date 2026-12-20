import { PHASE_INFO, PHASES, REPO_URL, skills } from "./data";

export function Overview() {
  return (
    <>
      <h1>Skills</h1>
      <p className="lede">
        {skills.length} agent skills, grouped by the stage of work they help with. Each one is a{" "}
        <code>SKILL.md</code> file that Claude Code and other agents load on demand.
      </p>
      <p>
        <a className="ghlink" href="#/map">
          See how the skills connect →
        </a>{" "}
        <a className="ghlink" href={REPO_URL}>
          Source on GitHub
        </a>
      </p>

      <ol className="phasecols">
        {PHASES.map((phase) => (
          <li key={phase} style={{ "--c": `var(--${phase})` } as React.CSSProperties}>
            <h2>{PHASE_INFO[phase].label}</h2>
            <p className="small">{PHASE_INFO[phase].blurb}</p>
            <ul>
              {skills
                .filter((skill) => skill.phase === phase)
                .map((skill) => (
                  <li key={skill.name}>
                    <a href={`#/skill/${skill.name}`}>
                      <b>{skill.name}</b>
                      <span>{skill.summary}</span>
                    </a>
                  </li>
                ))}
            </ul>
          </li>
        ))}
      </ol>
    </>
  );
}
