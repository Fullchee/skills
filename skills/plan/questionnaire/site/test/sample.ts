import type { Questionnaire } from "#page/types.ts";

export const sample: Questionnaire = {
  title: "Sleep tracker: what to build first",
  to: "Sam",
  from: "Alex",
  lede: "These questions settle the first release.",
  howto: ["About 5 minutes."],
  terms: { widget: "A small view on the phone's home screen." },
  presets: [{ label: "Not sure", impact: "We ask again later.", source: "decision" }],
  sections: [
    {
      title: "Scope",
      questions: [
        {
          id: "first",
          title: "Which part ships first?",
          type: "one",
          why: "The widget needs a new screen.",
          note: "",
          image: null,
          options: [
            { label: "The widget", impact: "Takes a week.", source: null },
            { label: "The chart", impact: "Takes a day.", source: "docs/plan.md" },
          ],
        },
        { id: "why", title: "What do you use today?", type: "text", why: "", note: "", image: null, options: [] },
      ],
    },
  ],
};
