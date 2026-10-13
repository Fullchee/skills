# The playwright skill never records video

The playwright skill used to record video when a user asked for one. Those videos were poor demos: most of their length was page loads, and the specs click through steps faster than a viewer can follow. Getting a watchable video meant tuning waits, pacing, and framing for each spec, which cost many tokens and iterations per PR. So the skill now never records video, even on request, and the harness and Publish scripts have no video path. Annotated screenshots, before/after side-by-sides, and the Playwright trace show the change instead. The trace already gives a step-by-step replay to anyone who wants to see the flow.

## Considered Options

- **Keep video opt-in** (the old behaviour). Rejected: users kept asking for it, and each request brought back the same tuning cost for a result that was still hard to watch.
- **Slow the specs down for video** (`slowMo`, explicit pauses). Rejected: it makes runs slower and still needs tuning per spec to look right.
