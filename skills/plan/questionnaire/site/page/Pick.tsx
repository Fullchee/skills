import { useId, useState } from "react";
import type { KeyboardEvent } from "react";
import { usePage } from "#page/context.ts";
import { Impact } from "#page/Impact.tsx";
import { pickedLabels } from "#page/model.ts";
import type { Choice, Question } from "#page/types.ts";

const ARROW_KEYS = new Map<string, (index: number, count: number) => number>([
  ["ArrowRight", (index, count) => (index + 1) % count],
  ["ArrowDown", (index, count) => (index + 1) % count],
  ["ArrowLeft", (index, count) => (index - 1 + count) % count],
  ["ArrowUp", (index, count) => (index - 1 + count) % count],
  ["Home", () => 0],
  ["End", (_, count) => count - 1],
]);

/** The options lead; the presets sit on a quieter "Or:" row, so they don't read as answers. */
function Choices({
  question,
  kind,
  picked,
  onPick,
  tabIndexOf,
}: {
  question: Question;
  kind: "radio" | "checkbox";
  picked: string[];
  onPick: (choice: Choice, index: number) => void;
  tabIndexOf?: (index: number) => number;
}) {
  const { questionnaire } = usePage();
  const [hover, setHover] = useState<Choice | null>(null);
  const orId = useId();
  const { options } = question;
  const { presets } = questionnaire;

  const button = (choice: Choice, index: number, className: string) => (
    <button
      key={choice.label}
      type="button"
      className={className}
      role={kind}
      aria-checked={picked.includes(choice.label)}
      tabIndex={tabIndexOf?.(index)}
      onClick={() => onPick(choice, index)}
      onPointerEnter={() => setHover(choice)}
      onPointerLeave={() => setHover(null)}
      onFocus={() => setHover(choice)}
      onBlur={() => setHover(null)}
    >
      {choice.label}
    </button>
  );

  return (
    <>
      <div className="opts">{options.map((choice, i) => button(choice, i, "opt"))}</div>
      {presets.length > 0 && (
        <div className="opts opt-presets" role="group" aria-labelledby={orId}>
          <span className="opt-or" id={orId}>
            Or:
          </span>
          {presets.map((choice, i) => button(choice, options.length + i, "opt opt-preset"))}
        </div>
      )}
      <Impact picked={[...options, ...presets].filter(({ label }) => picked.includes(label))} hover={hover} />
    </>
  );
}

export function PickOne({ question }: { question: Question }) {
  const { questionnaire, answers, save, openNote, mode } = usePage();
  const [focused, setFocused] = useState<number | null>(null);
  const picked = pickedLabels(answers[question.id]);
  const { presets } = questionnaire;
  const choices = [...question.options, ...presets];
  const tabStop = focused ?? Math.max(0, choices.findIndex(({ label }) => picked.includes(label)));

  const pick = (choice: Choice, index: number) => {
    setFocused(index);

    if (picked.includes(choice.label)) return save(question.id, { value: null });
    save(question.id, { value: choice.label });

    if (presets.includes(choice)) openNote(question.id);
    else if (mode === "step") document.getElementById("step-next")?.focus();
  };

  // WAI-ARIA radio group: one Tab stop; arrows move focus, Space or Enter picks, so an arrow key never saves.
  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    const move = ARROW_KEYS.get(event.key);

    if (!move) return;
    event.preventDefault();
    const target = move(tabStop, choices.length);
    setFocused(target);
    event.currentTarget.querySelectorAll<HTMLButtonElement>('[role="radio"]')[target]?.focus();
  };

  return (
    <div className="field" role="radiogroup" aria-label={question.title} onKeyDown={onKeyDown}>
      <Choices
        question={question}
        kind="radio"
        picked={picked}
        onPick={pick}
        tabIndexOf={(index) => (index === tabStop ? 0 : -1)}
      />
    </div>
  );
}

export function PickMany({ question }: { question: Question }) {
  const { questionnaire, answers, save, openNote } = usePage();
  const picked = pickedLabels(answers[question.id]);

  const pick = (choice: Choice) => {
    if (picked.includes(choice.label)) {
      return save(question.id, { value: picked.filter((label) => label !== choice.label) });
    }

    save(question.id, { value: [...picked, choice.label] });

    if (questionnaire.presets.includes(choice)) openNote(question.id);
  };

  return (
    <div className="field" role="group" aria-label={question.title}>
      <Choices question={question} kind="checkbox" picked={picked} onPick={pick} />
    </div>
  );
}
