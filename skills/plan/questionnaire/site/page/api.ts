import type { AnswerPatch, Questionnaire, Saved } from "#page/types.ts";

/** The recipient's secret link, without a trailing slash; every request hangs off it. */
const base = () => location.pathname.replace(/\/$/u, "");

async function request<T>(path: string, body?: AnswerPatch | { done: boolean }): Promise<T> {
  const response = await fetch(
    `${base()}/${path}`,
    // keepalive lets the last save finish when the recipient closes the tab.
    body && { method: "PUT", body: JSON.stringify(body), keepalive: true },
  );

  if (!response.ok) throw new Error(`${path}: ${response.status}`);

  // SAFETY: each caller names the type that the Worker returns for its path.
  return (await response.json()) as T;
}

export const readQuestionnaire = () => request<Questionnaire>("questionnaire");

export const readSaved = () => request<Saved>("answers");

export const putAnswer = (questionId: string, patch: AnswerPatch) =>
  request<{ at: string }>(`answers/${questionId}`, patch);

export const putDone = (done: boolean) => request<{ doneAt: string | null }>("done", { done });

export const imageUrl = (src: string) => `${base()}/${src}`;
