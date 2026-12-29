import type { Ref } from "react";
import { usePage } from "#page/context.ts";
import { fmtWhen, plural } from "#page/format.ts";
import { isAnswered, numberedSections, questionsOf, summary } from "#page/model.ts";

export type Done = { at: string | null; isBusy: boolean; mark: (done: boolean) => void };

/** How many answers are in, and the Done button. */
export function Finish({ done }: { done: Done }) {
  const { questionnaire, answers } = usePage();
  const questions = questionsOf(questionnaire);
  const open = questions.filter(({ id }) => !isAnswered(answers[id])).length;

  return (
    <>
      <p className="lede">
        {open
          ? `${questions.length - open} of ${questions.length} answered. ${open} still open.`
          : `All ${plural(questions.length, "question")} answered.`}
      </p>
      {done.at ? (
        <div className="done-panel" role="status">
          <span>
            Marked done {fmtWhen(done.at)}. {questionnaire.from} can see your answers. You can still change them.
          </span>
          <button type="button" className="link-btn" disabled={done.isBusy} onClick={() => done.mark(false)}>
            Undo
          </button>
        </div>
      ) : (
        <div className="review-actions">
          <button type="button" className="btn primary" disabled={done.isBusy} onClick={() => done.mark(true)}>
            {open ? `Mark done with ${open} open` : "Mark done"}
          </button>
        </div>
      )}
    </>
  );
}

export function Review({
  done,
  titleRef,
  onEdit,
}: {
  done: Done;
  titleRef: Ref<HTMLHeadingElement>;
  onEdit: (index: number) => void;
}) {
  const { questionnaire, answers } = usePage();

  return (
    <section id="review" aria-labelledby="review-title">
      <h2 id="review-title" tabIndex={-1} ref={titleRef}>
        Review your answers
      </h2>
      {numberedSections(questionnaire).map(({ section, first }) => (
        <div key={first} className="review-group">
          <h3>{section.title}</h3>
          {section.questions.map((question, q) => {
            const i = first + q;
            const text = summary(answers[question.id]);

            return (
              <div key={question.id} className="review-row">
                <div className="rq">
                  Q{i + 1} · {question.title}
                </div>
                <button type="button" className="link-btn" aria-label={`Edit Q${i + 1}`} onClick={() => onEdit(i)}>
                  Edit
                </button>
                <div className={`ra ${text ? "" : "none"}`} dir="auto">
                  {text || "No answer yet"}
                </div>
              </div>
            );
          })}
        </div>
      ))}
      <Finish done={done} />
    </section>
  );
}
