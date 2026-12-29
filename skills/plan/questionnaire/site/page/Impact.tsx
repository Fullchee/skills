import type { Choice } from "#page/types.ts";
import { usePage } from "#page/context.ts";

/** A URL links to itself; a file path shows its file name, with the full path on hover. */
function Source({ source }: { source: string }) {
  if (/^https?:\/\//u.test(source) && URL.canParse(source)) {
    const { hostname, pathname } = new URL(source);

    return (
      <a href={source} target="_blank" rel="noreferrer">
        {hostname + (pathname === "/" ? "" : pathname)}
      </a>
    );
  }

  return <span title={source}>{/^\S+\.\w+$/u.test(source) ? source.split("/").pop() : source}</span>;
}

function ChoiceImpact({ choice, isNamed }: { choice: Choice; isNamed: boolean }) {
  return (
    <>
      <p>
        {isNamed && <b>{choice.label}: </b>}
        {choice.impact} {choice.source === null && <span className="tag guess">Guess</span>}
      </p>
      {choice.source !== null && choice.source !== "decision" && (
        <p className="src">
          Source: <Source source={choice.source} />
        </p>
      )}
    </>
  );
}

/** What a pick means; a hovered or focused option previews its own impact. */
export function Impact({ picked, hover }: { picked: Choice[]; hover: Choice | null }) {
  const { mode } = usePage();
  const shown = hover ? [hover] : picked;

  if (shown.length === 0) {
    // With every question on one page the hint would repeat on each card, so only the card in use shows it.
    return (
      <div className={mode === "scroll" ? "impact empty hint-on-use" : "impact empty"}>
        <p>Pick an option to see what it means.</p>
      </div>
    );
  }

  return (
    <>
      <div className="impact">
        <span className="impact-label">{hover ? "If you pick this" : "What this means"}</span>
        {shown.map((choice) => (
          <ChoiceImpact key={choice.label} choice={choice} isNamed={shown.length > 1} />
        ))}
      </div>
      {/* Only a pick is announced; a hover or focus preview changes the panel silently. */}
      <p className="sr-only" aria-live="polite">
        {picked.map((choice) => `${choice.label}: ${choice.impact}`).join(" ")}
      </p>
    </>
  );
}
