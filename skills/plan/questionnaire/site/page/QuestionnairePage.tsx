import { useCallback, useEffect, useMemo, useState } from "react";
import { PageContext } from "#page/context.ts";
import type { Mode } from "#page/context.ts";
import { cardId, keepBelowBar } from "#page/dom.ts";
import { answersAsText, isAnswered, numberedSections, questionsOf } from "#page/model.ts";
import { QuestionCard } from "#page/QuestionCard.tsx";
import { Finish } from "#page/Review.tsx";
import type { Done } from "#page/Review.tsx";
import { Stepper } from "#page/Stepper.tsx";
import type { Move } from "#page/Stepper.tsx";
import { Toast } from "#page/Toast.tsx";
import type { ToastMessage } from "#page/Toast.tsx";
import type { Questionnaire, Saved } from "#page/types.ts";
import { useAnswers } from "#page/useAnswers.ts";

const REVIEW = "review";

function hashFor(ids: readonly string[], index: number): string {
  return `#${ids[index] ?? REVIEW}`;
}

/** The question that `#<id>` or `#review` names, or null when it names none. */
function indexFromHash(ids: readonly string[]): number | null {
  const name = location.hash.slice(1);

  if (name === REVIEW) return ids.length;
  const index = ids.indexOf(name);

  return index === -1 ? null : index;
}

function directionOf(from: number, to: number): Move["direction"] {
  if (to === from) return null;

  return to > from ? "fwd" : "back";
}

/** With every question on one page, the first card still showing below the sticky bar. */
function firstShownIndex(ids: readonly string[]): number {
  const barBottom = document.getElementById("bar")?.getBoundingClientRect().bottom ?? 0;
  const index = ids.findIndex((id) => {
    const bottom = document.getElementById(cardId(id))?.getBoundingClientRect().bottom ?? 0;

    return bottom > barBottom;
  });

  return index === -1 ? ids.length : index;
}

function AllQuestions({ questionnaire, done, start }: { questionnaire: Questionnaire; done: Done; start: string }) {
  useEffect(() => {
    const card = document.getElementById(start);
    card?.scrollIntoView();
    keepBelowBar(card);
  }, [start]);

  return (
    <main className="wrap">
      {numberedSections(questionnaire).map(({ section, first }) => (
        <section key={first} className="group">
          <h2>{section.title}</h2>
          {section.questions.map((question, q) => (
            <QuestionCard key={question.id} question={question} num={first + q + 1} />
          ))}
        </section>
      ))}
      <section id="finish" aria-labelledby="finish-title">
        <h2 id="finish-title">Finish</h2>
        <Finish done={done} />
      </section>
    </main>
  );
}

export function QuestionnairePage({ questionnaire, saved }: { questionnaire: Questionnaire; saved: Saved }) {
  const ids = useMemo(() => questionsOf(questionnaire).map(({ id }) => id), [questionnaire]);
  const { answers, doneAt, hasFailed, save, saveAll, markDone } = useAnswers(saved);
  const [mode, setMode] = useState<Mode>("step");
  const [notes, setNotes] = useState<ReadonlySet<string>>(new Set());
  const [isBusy, setIsBusy] = useState(false);
  const [toast, setToast] = useState<ToastMessage | null>(null);

  const [{ index, move }, setPlace] = useState<{ index: number; move: Move }>(() => {
    // Without a link to one question, the page opens where the recipient stopped.
    const firstOpen = ids.findIndex((id) => !isAnswered(saved.answers[id]));

    return {
      index: indexFromHash(ids) ?? (firstOpen === -1 ? ids.length : firstOpen),
      move: { direction: null, focus: false, seq: 0 },
    };
  });

  const showToast = (text: string) => setToast((prev) => ({ text, seq: (prev?.seq ?? 0) + 1 }));

  const goTo = useCallback(
    (target: number, focus = true) =>
      setPlace((prev) => ({
        index: target,
        move: { direction: directionOf(prev.index, target), focus, seq: prev.move.seq + 1 },
      })),
    [],
  );

  useEffect(() => history.replaceState(null, "", hashFor(ids, index)), [ids, index]);

  useEffect(() => {
    const onHashChange = () => {
      const target = indexFromHash(ids);

      if (target !== null) goTo(target);
    };

    window.addEventListener("hashchange", onHashChange);

    return () => window.removeEventListener("hashchange", onHashChange);
  }, [ids, goTo]);

  const mark = async (isDone: boolean) => {
    setIsBusy(true);

    try {
      // Done tells the owner to read the answers, so every answer has to be saved first.
      if (!(await saveAll())) return showToast("Some answers didn't save. Try again, then mark done.");
      await markDone(isDone);
    } catch {
      showToast("That didn't save. Check your connection and try again.");
    } finally {
      setIsBusy(false);
    }
  };

  const copyAnswers = async () => {
    try {
      await navigator.clipboard.writeText(answersAsText(questionnaire, answers));
      showToast("Copied your answers as text.");
    } catch {
      showToast("Your browser blocked the copy.");
    }
  };

  const switchMode = () => {
    if (mode === "scroll") goTo(firstShownIndex(ids));
    setMode(mode === "step" ? "scroll" : "step");
  };

  const page = useMemo(
    () => ({
      questionnaire,
      answers,
      mode,
      save,
      isNoteOpen: (id: string) => notes.has(id),
      openNote: (id: string) => setNotes((prev) => new Set(prev).add(id)),
    }),
    [questionnaire, answers, mode, save, notes],
  );

  const done: Done = { at: doneAt, isBusy, mark };
  const answered = ids.filter((id) => isAnswered(answers[id])).length;

  return (
    <PageContext.Provider value={page}>
      <div className="wrap">
        <header className="intro">
          <div className="eyebrow">For {questionnaire.to}</div>
          <h1>{questionnaire.title}</h1>
          {questionnaire.lede && <p className="lede">{questionnaire.lede}</p>}
          {questionnaire.howto.length > 0 && (
            <ul className="howto">
              {questionnaire.howto.map((line) => (
                <li key={line}>{line}</li>
              ))}
            </ul>
          )}
        </header>

        <div className="bar" id="bar">
          <span className="count">
            <b>
              {answered} / {ids.length}
            </b>{" "}
            answered
          </span>
          <div className="spacer" />
          <button type="button" className="btn" onClick={switchMode}>
            {mode === "scroll" ? "Show one at a time" : "Show all"}
          </button>
          <button type="button" className="btn" onClick={copyAnswers}>
            Copy answers
          </button>
        </div>

        {hasFailed && (
          <div className="notice warn" role="alert">
            <span>Some answers didn&apos;t save. Keep this page open and check your connection.</span>
            <button type="button" className="link-btn" onClick={() => void saveAll()}>
              Try again
            </button>
          </div>
        )}

        {mode === "step" ? (
          <Stepper index={index} move={move} done={done} onGo={goTo} />
        ) : (
          <AllQuestions
            questionnaire={questionnaire}
            done={done}
            start={index < ids.length ? cardId(ids[index]!) : "finish"}
          />
        )}

        <footer>Questions from {questionnaire.from}. Anyone with this link can see and change these answers.</footer>
      </div>
      <Toast message={toast} />
    </PageContext.Provider>
  );
}
