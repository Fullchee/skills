import { ArrowRight, Check, Circle } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import type { FocusEvent } from "react";
import { usePage } from "#page/context.ts";
import { plural } from "#page/format.ts";
import { isAnswered, numberedSections, questionsOf } from "#page/model.ts";

/** The "Question 3 of 12" button and its list of every question, to jump anywhere. */
export function ProgressJump({ index, onGo }: { index: number; onGo: (index: number) => void }) {
  const { questionnaire, answers } = usePage();
  const [isOpen, setIsOpen] = useState(false);
  const wrap = useRef<HTMLDivElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  const total = questionsOf(questionnaire).length;
  const isAtReview = index >= total;

  useEffect(() => {
    if (!isOpen) return;
    wrap.current?.querySelector<HTMLButtonElement>(".jump-item[aria-current]")?.focus();

    const onClick = ({ target }: MouseEvent) => {
      if (!(target instanceof Node) || !wrap.current?.contains(target)) setIsOpen(false);
    };

    const onKey = ({ key }: KeyboardEvent) => {
      if (key !== "Escape") return;
      setIsOpen(false);
      button.current?.focus();
    };

    document.addEventListener("click", onClick);
    document.addEventListener("keydown", onKey);

    return () => {
      document.removeEventListener("click", onClick);
      document.removeEventListener("keydown", onKey);
    };
  }, [isOpen]);

  // A null relatedTarget is a click on something unfocusable; the document click handler covers that.
  const closeOnFocusLeave = ({ relatedTarget }: FocusEvent) => {
    if (relatedTarget instanceof Node && !wrap.current?.contains(relatedTarget)) setIsOpen(false);
  };

  const go = (i: number) => {
    setIsOpen(false);
    onGo(i);
  };

  return (
    <div className="jump-wrap" ref={wrap} onBlur={closeOnFocusLeave}>
      <button ref={button} type="button" className="btn" aria-expanded={isOpen} onClick={() => setIsOpen(!isOpen)}>
        {isAtReview ? `All ${plural(total, "question")}` : `Question ${index + 1} of ${total}`}
      </button>
      {isOpen && (
        <div className="jump-list">
          {numberedSections(questionnaire).map(({ section, first }) => (
            <div key={first} className="contents">
              <h4>{section.title}</h4>
              {section.questions.map((question, q) => {
                const i = first + q;
                const hasAnswer = isAnswered(answers[question.id]);
                const Mark = hasAnswer ? Check : Circle;

                return (
                  <button
                    key={question.id}
                    type="button"
                    className={`jump-item ${hasAnswer ? "answered" : ""}`}
                    aria-current={i === index ? "step" : undefined}
                    aria-label={`Q${i + 1}, ${hasAnswer ? "answered" : "not answered"}: ${question.title}`}
                    onClick={() => go(i)}
                  >
                    <Mark className="mark" size={14} aria-hidden />
                    <span className="num">Q{i + 1}</span>
                    <span>{question.title}</span>
                  </button>
                );
              })}
            </div>
          ))}
          <button
            type="button"
            className="jump-item"
            aria-current={isAtReview ? "step" : undefined}
            onClick={() => go(total)}
          >
            <ArrowRight className="mark" size={14} aria-hidden />
            <span className="num" />
            <span>Review answers</span>
          </button>
        </div>
      )}
    </div>
  );
}
