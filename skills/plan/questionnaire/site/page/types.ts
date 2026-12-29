/** The JSON that `questionnaire.py publish` builds from the Markdown, and the answers the page saves. */

export type Choice = {
  label: string;
  impact: string;
  /** Null means the impact is a guess; "decision" means it only restates the pick. */
  source: string | null;
};

export type Question = {
  id: string;
  title: string;
  type: "one" | "many" | "number" | "text";
  why: string;
  note: string;
  image: { src: string; size: string; caption: string } | null;
  options: Choice[];
};

export type Section = { title: string; questions: Question[] };

export type Questionnaire = {
  title: string;
  to: string;
  from: string;
  lede: string;
  howto: string[];
  terms: Record<string, string>;
  /** Extra choices such as "Not sure", offered on every pick question. */
  presets: Choice[];
  sections: Section[];
};

export type AnswerValue = string | string[] | number | null;

export type AnswerPatch = { value?: AnswerValue; note?: string };

export type Answer = { value: AnswerValue; note: string; at: string };

export type Answers = Record<string, Answer>;

export type Saved = { answers: Answers; doneAt: string | null };
