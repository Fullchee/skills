---
paths: ["**/package.json", "**/pnpm-lock.yaml", "**/package-lock.json", "**/yarn.lock", "**/pyproject.toml", "**/uv.lock", "**/requirements*.txt"]
---

# Dependencies
- Don't add a version override, resolution or pin (`overrides`, `resolutions`, `pnpm.overrides`, exact-version pins) unless you show it is needed. Remove it, re-resolve the lockfile, and confirm the conflict still appears. Flag an override whose comment names a cause (such as "X pulls in Y@18") that the lockfile does not show.
