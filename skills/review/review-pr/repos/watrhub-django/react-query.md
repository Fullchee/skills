---
domain: frontend
paths: "**/reactQuery/**/*.{ts,tsx}"
---

# Repo rules: WatrHub/watrhub-django React Query
- Query functions use the `nautilus*Request` helpers from `src/network/index.ts`.
- Use the key factories in `src/reactQuery/keys.tsx`, never inline key arrays.
- Type hooks with types from the generated `./apiTypes` (never edit it). If no matching type exists, flag it rather than defining one inline.
