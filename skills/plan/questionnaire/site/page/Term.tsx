import { useId, useState } from "react";
import { usePage } from "#page/context.ts";
import { splitTerms } from "#page/terms.ts";

/**
 * Splits text into its inline part, where each known term is a button, and the definitions of the opened terms.
 * A heading keeps its definitions outside itself, so its spoken name stays the question.
 */
export function useTermText(text: string) {
  const { questionnaire } = usePage();
  const baseId = useId();
  const [open, setOpen] = useState<ReadonlySet<string>>(new Set());
  const segments = splitTerms(text, questionnaire.terms);
  const idOf = (i: number) => `${baseId}-term-${i}`;

  const toggle = (term: string) => {
    const next = new Set(open);

    if (!next.delete(term)) next.add(term);
    setOpen(next);
  };

  const inline = segments.map((segment, i) =>
    typeof segment === "string" ? (
      segment
    ) : (
      <button
        key={i}
        type="button"
        className="term"
        aria-expanded={open.has(segment.term)}
        aria-controls={idOf(i)}
        onClick={() => toggle(segment.term)}
      >
        {segment.term}
      </button>
    ),
  );

  const definitions = segments.map((segment, i) =>
    typeof segment !== "string" && open.has(segment.term) ? (
      <p key={i} id={idOf(i)} className="term-def">
        <dfn>{segment.term}</dfn> {segment.definition}
      </p>
    ) : null,
  );

  return { inline, definitions };
}

/** Text with each known term turned into a tap-to-define button; definitions follow the text. */
export function TermText({ text }: { text: string }) {
  const { inline, definitions } = useTermText(text);

  return (
    <>
      {inline}
      {definitions}
    </>
  );
}
