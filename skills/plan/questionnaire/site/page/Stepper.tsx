import { useEffect, useRef } from "react";
import { usePage } from "#page/context.ts";
import { keepBelowBar } from "#page/dom.ts";
import { isAnswered } from "#page/model.ts";
import { ProgressJump } from "#page/ProgressJump.tsx";
import { QuestionCard } from "#page/QuestionCard.tsx";
import { Review } from "#page/Review.tsx";
import type { Done } from "#page/Review.tsx";

/** One step of navigation; `seq` changes on every move, so the card replays its slide. */
export type Move = { direction: "fwd" | "back" | null; focus: boolean; seq: number };

/** One question at a time, then the review screen when `index` is past the last question. */
export function Stepper({
  index,
  move,
  done,
  onGo,
}: {
  index: number;
  move: Move;
  done: Done;
  onGo: (index: number) => void;
}) {
  const { questionnaire, answers } = usePage();
  const heading = useRef<HTMLHeadingElement>(null);
  const sectionTitle = useRef<HTMLHeadingElement>(null);
  const reviewTitle = useRef<HTMLHeadingElement>(null);
  const placed = questionnaire.sections.flatMap((section) => section.questions.map((question) => ({ section, question })));
  const current = placed[index];
  const startsSection = !!current && current.section.questions[0] === current.question;
  const firstOpen = placed.findIndex(({ question }) => !isAnswered(answers[question.id]));

  // Focus follows each move once; later renders of the same move leave focus where the reader put it.
  const focusedSeq = useRef(-1);

  useEffect(() => {
    if (!move.focus || focusedSeq.current === move.seq) return;
    focusedSeq.current = move.seq;
    const target = heading.current ?? reviewTitle.current;
    target?.focus({ preventScroll: true });
    keepBelowBar(startsSection ? sectionTitle.current : (target?.closest("article, section") ?? null));
  }, [move.seq, move.focus, startsSection]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const { target, key, isComposing, shiftKey, metaKey, ctrlKey, altKey } = event;

      if (!current || key !== "Enter" || isComposing || shiftKey || metaKey || ctrlKey || altKey) return;

      if (target instanceof Element && target.closest("button, a, textarea")) return;

      if (target instanceof HTMLInputElement) target.blur();
      event.preventDefault();
      onGo(index + 1);
    };

    document.addEventListener("keydown", onKey);

    return () => document.removeEventListener("keydown", onKey);
  }, [index, current, onGo]);

  return (
    <>
      <main className="wrap">
        {current ? (
          <section className="group">
            <h2 ref={sectionTitle}>{current.section.title}</h2>
            <QuestionCard
              key={`${current.question.id}:${move.seq}`}
              question={current.question}
              num={index + 1}
              headingRef={heading}
              className={move.direction ? `slide-${move.direction}` : ""}
            />
          </section>
        ) : (
          <Review done={done} titleRef={reviewTitle} onEdit={onGo} />
        )}
      </main>
      <nav className="stepnav" aria-label="Question navigation">
        <button type="button" className="btn" disabled={index === 0} onClick={() => onGo(index - 1)}>
          Back
        </button>
        <ProgressJump index={index} onGo={onGo} />
        <div className="spacer" />
        {!current && firstOpen !== -1 && (
          <button type="button" className="btn" onClick={() => onGo(firstOpen)}>
            Next unanswered
          </button>
        )}
        {current && (
          <>
            <span className="hint enter-hint">Enter for next</span>
            <button type="button" id="step-next" className="btn primary" onClick={() => onGo(index + 1)}>
              {index === placed.length - 1 ? "Review answers" : "Next"}
            </button>
          </>
        )}
      </nav>
    </>
  );
}
