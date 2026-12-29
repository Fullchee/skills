import { useEffect, useRef, useState } from "react";
import type { Ref } from "react";
import { imageUrl } from "#page/api.ts";
import { usePage } from "#page/context.ts";
import { cardId } from "#page/dom.ts";
import { fmtWhen } from "#page/format.ts";
import { isAnswered, pickedLabels } from "#page/model.ts";
import { PickMany, PickOne } from "#page/Pick.tsx";
import { TermText, useTermText } from "#page/Term.tsx";
import type { Question } from "#page/types.ts";
import { useDraft } from "#page/useDraft.ts";

function Figure({ image }: { image: NonNullable<Question["image"]> }) {
  const [isBroken, setIsBroken] = useState(false);

  return (
    <figure className={image.size}>
      {isBroken ? (
        <p className="img-missing">The image didn&apos;t load. Reload the page to try again.</p>
      ) : (
        <img src={imageUrl(image.src)} alt={image.caption} loading="lazy" onError={() => setIsBroken(true)} />
      )}
      {image.caption && <figcaption>{image.caption}</figcaption>}
    </figure>
  );
}

function NumberField({ question }: { question: Question }) {
  const { answers, save } = usePage();
  const draft = useDraft(String(answers[question.id]?.value ?? ""), (text) =>
    save(question.id, { value: text === "" ? null : Number(text) }),
  );

  return <input type="number" inputMode="decimal" step="any" aria-label={question.title} {...draft} />;
}

function TextField({ question }: { question: Question }) {
  const { answers, save } = usePage();
  const draft = useDraft(String(answers[question.id]?.value ?? ""), (text) =>
    save(question.id, { value: text || null }),
  );

  return <textarea rows={4} dir="auto" aria-label={question.title} {...draft} />;
}

/** Pick questions hide the note behind "Add a note" until a preset or an existing note opens it. */
function Note({ question }: { question: Question }) {
  const { questionnaire, answers, save, isNoteOpen, openNote } = usePage();
  const answer = answers[question.id];
  const hasPreset = questionnaire.presets.some(({ label }) => pickedLabels(answer).includes(label));
  const isPick = question.type === "one" || question.type === "many";
  const isOpen = !isPick || isNoteOpen(question.id) || hasPreset || !!answer?.note;
  const draft = useDraft(answer?.note ?? "", (note) => save(question.id, { note }));
  const area = useRef<HTMLTextAreaElement>(null);
  const focusOnOpen = useRef(false);
  const id = `note-${question.id}`;

  useEffect(() => {
    if (isOpen && focusOnOpen.current) area.current?.focus();
    focusOnOpen.current = false;
  }, [isOpen]);

  if (!isOpen) {
    return (
      <button
        type="button"
        className="note-toggle"
        onClick={() => {
          focusOnOpen.current = true;
          openNote(question.id);
        }}
      >
        Add a note
      </button>
    );
  }

  return (
    <>
      <label className="note-label" htmlFor={id}>
        {question.note || "Note"}
      </label>
      <textarea id={id} ref={area} rows={2} dir="auto" {...draft} />
    </>
  );
}

const FIELDS = { one: PickOne, many: PickMany, number: NumberField, text: TextField };

export function QuestionCard({
  question,
  num,
  headingRef,
  className = "",
}: {
  question: Question;
  num: number;
  headingRef?: Ref<HTMLHeadingElement>;
  className?: string;
}) {
  const { answers } = usePage();
  const answer = answers[question.id];
  const Field = FIELDS[question.type];
  const title = useTermText(question.title);

  return (
    <article id={cardId(question.id)} className={`q ${isAnswered(answer) ? "answered" : ""} ${className}`}>
      <div className="q-head">
        <span className="q-num">Q{num}</span>
        <h3 tabIndex={-1} ref={headingRef}>
          {title.inline}
        </h3>
      </div>
      {title.definitions}
      {question.why && (
        <div className="why">
          <TermText text={question.why} />
        </div>
      )}
      {question.image && <Figure image={question.image} />}
      <Field question={question} />
      {(question.note || question.type === "one" || question.type === "many") && <Note question={question} />}
      <div className="meta">{isAnswered(answer) && answer?.at ? `Saved ${fmtWhen(answer.at)}` : ""}</div>
    </article>
  );
}
