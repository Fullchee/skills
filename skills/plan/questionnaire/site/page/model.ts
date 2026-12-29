import type { Answer, Answers, AnswerValue, Question, Questionnaire, Section } from "#page/types.ts";

export function questionsOf(questionnaire: Questionnaire): Question[] {
  return questionnaire.sections.flatMap((section) => section.questions);
}

/** A section and the zero-based index of its first question, so cards number straight through. */
export function numberedSections(questionnaire: Questionnaire): { section: Section; first: number }[] {
  let first = 0;

  return questionnaire.sections.map((section) => {
    const numbered = { section, first };
    first += section.questions.length;

    return numbered;
  });
}

function shownValue(value: AnswerValue): string {
  return Array.isArray(value) ? value.join(", ") : String(value ?? "");
}

export function isAnswered(answer: Answer | undefined): boolean {
  return !!answer && (shownValue(answer.value) !== "" || answer.note !== "");
}

/** The labels an answer picked: one for a pick-one question, any number for pick-many. */
export function pickedLabels(answer: Answer | undefined): string[] {
  const value = answer?.value;

  if (Array.isArray(value)) return value;

  return typeof value === "string" ? [value] : [];
}

export function summary(answer: Answer | undefined): string {
  if (!answer) return "";

  return [shownValue(answer.value), answer.note && `Note: ${answer.note}`].filter(Boolean).join(" | ");
}

export function answersAsText(questionnaire: Questionnaire, answers: Answers): string {
  const lines = [`${questionnaire.title}: answers`];

  for (const { section, first } of numberedSections(questionnaire)) {
    lines.push("", `## ${section.title}`);

    for (const [i, question] of section.questions.entries()) {
      lines.push(`- Q${first + i + 1} ${question.title}`, `  ${summary(answers[question.id]) || "(no answer)"}`);
    }
  }

  return lines.join("\n");
}
