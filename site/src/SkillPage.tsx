import { useEffect } from "react";
import { PHASE_INFO, PHASES, REPO_URL, skills, skillsByName, type Skill } from "./data";

function SkillLinks({ title, names, empty }: { title: string; names: string[]; empty: string }) {
  return (
    <div className="side">
      <h4>{title}</h4>
      {names.length === 0 && <span className="empty">{empty}</span>}
      {names.map((name) => {
        const other = skillsByName.get(name)!;
        return (
          <a key={name} href={`#/skill/${name}`} style={{ "--c": `var(--${other.phase})` } as React.CSSProperties}>
            {name}
            <small>{PHASE_INFO[other.phase].label}</small>
          </a>
        );
      })}
    </div>
  );
}

function Pager({ skill }: { skill: Skill }) {
  const index = skills.indexOf(skill);
  const prev = skills[index - 1];
  const next = skills[index + 1];
  return (
    <nav className="pager" aria-label="Previous and next skill">
      {prev ? <a href={`#/skill/${prev.name}`}>← {prev.name}</a> : <span />}
      {next ? <a href={`#/skill/${next.name}`}>{next.name} →</a> : <span />}
    </nav>
  );
}

export function SkillPage({ name }: { name: string }) {
  const skill = skillsByName.get(name);

  useEffect(() => {
    document.title = skill ? `${skill.name} · Skills` : "Skills";
    window.scrollTo(0, 0);
  }, [skill]);

  if (!skill) {
    return (
      <>
        <h1>No skill named “{name}”</h1>
        <p>
          It may have been renamed or removed. <a href="#/">See every skill.</a>
        </p>
      </>
    );
  }

  return (
    <article style={{ "--c": `var(--${skill.phase})` } as React.CSSProperties}>
      <div className="crumb">
        <a href="#/">Skills</a>/<span>{PHASE_INFO[skill.phase].label}</span>
      </div>
      <h1>{skill.name}</h1>
      <div className="chips">
        <span className="chip">
          <i aria-hidden="true" />
          {PHASE_INFO[skill.phase].label}
        </span>
        {skill.humanOnly && <span className="chip">Only you can start it</span>}
        {!skill.userInvocable && <span className="chip">Agents load it; no slash command</span>}
      </div>
      <div className="phases" aria-hidden="true">
        {PHASES.map((phase) => (
          <div key={phase} className={phase === skill.phase ? "on" : undefined}>
            {PHASE_INFO[phase].label}
          </div>
        ))}
      </div>
      <p className="lede">{skill.description}</p>
      {skill.userInvocable && (
        <p>
          Run it: <code>/{skill.name}{skill.argumentHint ? ` ${skill.argumentHint}` : ""}</code>
        </p>
      )}

      <section className="band">
        <h2>Connections</h2>
        <div className="hood">
          <SkillLinks title="Mentioned by" names={skill.usedBy} empty="No other skill names this one." />
          <div className="me">{skill.name}</div>
          <SkillLinks title="Mentions" names={skill.uses} empty="Names no other skill." />
        </div>
      </section>

      <section className="band">
        <h2>Instructions</h2>
        <p>
          <a className="ghlink" href={`${REPO_URL}/blob/main/${skill.path}`}>
            Open SKILL.md on GitHub
          </a>
        </p>
        <div className="md" dangerouslySetInnerHTML={{ __html: skill.html }} />
      </section>

      {skill.files.length > 0 && (
        <section className="band">
          <h2>Other files</h2>
          <ul className="files">
            {skill.files.map((file) => (
              <li key={file}>
                <a href={`${REPO_URL}/blob/main/${file}`}>
                  <code>{file.slice(skill.path.length - "SKILL.md".length)}</code>
                </a>
              </li>
            ))}
          </ul>
        </section>
      )}

      <Pager skill={skill} />
    </article>
  );
}
