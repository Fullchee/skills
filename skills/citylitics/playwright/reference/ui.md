# UI specs

Rules and gotchas for scenes driven through the React app. Model the spec on `examples/ui.spec.ts`.

## Rules

- **Checkpoints around the action:** call `checkpoint(page, "before: ...")` and `checkpoint(page, "after: ...")` around it, with `dismissDialogs(page)` before the "after" one.
- **Shoot an element, not the page.** The layout scrolls an inner container, so `page.screenshot({ fullPage: true })` stops at the viewport. For long cards, raise the viewport: `test.use({ viewport: { width: 1280, height: 2400 } })`.

## Gotchas

- **`toBeVisible()` ignores occlusion.** An AI Email output modal once sat over the tag being asserted: the test passed, but the screenshot showed only the modal.
- **`page.locator("main")` matches two nested `<main>` elements** (`ant-layout-content`). Use `.first()`.
- **antd:**
  - The "Actions" and "N Insights Selected" menus open on **hover**, not click.
  - Row selection test ids (`row-selection-row-<insight id>`) sit on a `<span>`: chain `.getByRole("checkbox")` before `.check()`.
  - Modals keep their DOM after closing, so filter dialogs with `{ visible: true }`.
- **LLM-backed features (AI Email) work locally**, but a response takes about 10s. `responseTo` waits up to 90s.
- **Edit mode isn't on the intfeeds page.** `/intfeeds/.../opportunity/:id` hardcodes `OpportunityTypeEnum.INDICATOR`, so its Edit toggle never renders, and `/opportunities/:id` redirects home. Instead, as `staff`:
  1. Open the intfeeds page and read the "Original Opportunity" link's `href` (`/intrpt/opportunity?opportunity_id=…&team_id=<opportunity's own team>`).
  2. `page.goto` that URL and click "Edit".
