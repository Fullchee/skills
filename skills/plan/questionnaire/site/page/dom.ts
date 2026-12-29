/** The DOM id of a question card, so links and scrolling can find it. */
export const cardId = (questionId: string) => `q-${questionId}`;

/** The sticky bar covers the top of the viewport; scroll so `el` starts just below it. */
export function keepBelowBar(el: Element | null) {
  const bar = document.getElementById("bar");

  if (!el || !bar) return;
  const barBottom = bar.getBoundingClientRect().bottom;
  const { top } = el.getBoundingClientRect();

  if (top < barBottom + 8) window.scrollBy({ top: top - barBottom - 12 });
}
