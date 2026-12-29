import { createContext, useContext } from "react";
import type { AnswerPatch, Answers, Questionnaire } from "#page/types.ts";

export type Mode = "step" | "scroll";

type PageContext = {
  questionnaire: Questionnaire;
  answers: Answers;
  mode: Mode;
  save: (questionId: string, patch: AnswerPatch) => void;
  isNoteOpen: (questionId: string) => boolean;
  openNote: (questionId: string) => void;
};

export const PageContext = createContext<PageContext | null>(null);

export function usePage(): PageContext {
  const page = useContext(PageContext);

  if (!page) throw new Error("usePage needs a PageContext provider");

  return page;
}
