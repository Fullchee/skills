import { PHASE_INFO, PHASES, skills } from "./data";
import type { Route } from "./route";
import { matchesQuery, snippet } from "./search";

interface Props {
  route: Route;
  query: string;
  onQuery: (query: string) => void;
}

export function Sidebar({ route, query, onQuery }: Props) {
  const matches = skills.filter((skill) => matchesQuery(skill, query));
  const current = route.page === "skill" ? route.name : null;

  return (
    <aside>
      <a className="brand" href="#/">
        <i aria-hidden="true">/</i>Skills
      </a>
      <input
        id="q"
        type="search"
        placeholder="Search every skill"
        aria-label="Search every skill"
        value={query}
        onChange={(event) => onQuery(event.target.value)}
      />
      {query.trim() && (
        <p className="small count" role="status">
          {matches.length === 0 ? "No skill mentions that." : `${matches.length} of ${skills.length} skills`}
        </p>
      )}
      <nav aria-label="Skills">
        <a className="maplink" href="#/" aria-current={route.page === "overview" ? "page" : undefined}>
          Overview
        </a>
        <a className="maplink" href="#/map" aria-current={route.page === "map" ? "page" : undefined}>
          Skill map
        </a>
        {PHASES.map((phase) => {
          const inPhase = matches.filter((skill) => skill.phase === phase);
          if (inPhase.length === 0) return null;
          return (
            <div className="navgrp" key={phase} style={{ "--c": `var(--${phase})` } as React.CSSProperties}>
              <h4>
                <i aria-hidden="true" />
                {PHASE_INFO[phase].label}
              </h4>
              {inPhase.map((skill) => {
                const hit = query.trim() ? snippet(skill, query) : null;
                return (
                  <a
                    key={skill.name}
                    href={`#/skill/${skill.name}`}
                    aria-current={current === skill.name ? "page" : undefined}
                  >
                    <span>
                      {skill.name}
                      {hit && <small className="hit">{hit}</small>}
                    </span>
                  </a>
                );
              })}
            </div>
          );
        })}
      </nav>
    </aside>
  );
}
