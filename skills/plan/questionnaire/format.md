# Questionnaire format

One file per recipient: `docs/questionnaires/<slug>.md`. Images go in `docs/questionnaires/img/`.

```md
---
title: Sleep tracker: what to build first
to: Sam
from: Alex
presets: [not-sure, discuss, not-mine]
terms:
  widget: A small view on the phone's home screen.
---

These questions settle the first release.

- About 5 minutes. Answers save as you go.

## Scope

### Which part ships first? {#first-part}

Why: The widget needs a new screen, and the chart does not.
Image: img/parts.png | phone | The two parts
Type: one
Note: Is there a date it has to be ready by?

- The widget — Takes about a week. (guess)
- The chart — Takes a day. (source: docs/plan.md)
- Neither — We stop here. (source: decision)

### Anything else? {#anything-else}

Type: text
```

- **Intro**: text before the first `##` shows under the title. Its bullets say how to answer.
- **Types**: `one`, `many`, `number`, `text`. Pick types (`one`, `many`) take 2 to 4 options.
- **Ids**: answers are stored by id. When you reword a question, keep its id.
- **Labels**: a pick is stored as the option's label. When you rename a label after publish, the old pick no longer shows as picked.
- **Impact**: the text after `—` says what happens if the recipient picks this option.
- **Source**: a URL shows as a link and a file path shows as its file name. `decision` marks an impact that only restates the pick. `(guess)` shows a Guess badge.
- **Presets**: extra choices under every pick question. Each one opens the note.
- **Terms**: the first mention in a title or `Why:` becomes a tap-to-define button.
- **Images**: `img/<name> | wide or phone | caption`. PNG, JPEG, WebP or GIF.

`collect` adds `Answer:` and `Answer note:` lines. Leave them in place: the page ignores them, and the next `collect` updates them.
