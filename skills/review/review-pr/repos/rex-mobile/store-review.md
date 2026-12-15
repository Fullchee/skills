---
paths: "{app.json,app.config.ts,eas.json,package.json}"
---

# Repo rules: rex-mobile store review
- When a change touches iOS or Android config, permissions, native dependencies or submit settings, check it against Apple and Google review rules. Read the Expo plugin's `eas-app-stores` references (`ios-app-store.md`, `testflight.md`, `play-store.md`; Glob `~/.claude/plugins/cache/claude-plugins-official/expo/*/skills/eas-app-stores/references/`) and the repo's `docs/research/*app-store-approval*.md` checklist. Signs: a new native package that links a protected API (Photos, Face ID, camera, location, contacts) with no purpose string in `app.json` `ios.infoPlist` or its plugin options, since Apple rejects the upload (ITMS-90683) even when the JS never calls it; a purpose string left at a plugin's default or one that only names the resource; a new Android permission that REX doesn't use and `android.blockedPermissions` doesn't block. Fix: add a specific purpose string that says why REX needs the API (or that it doesn't), or block the permission.
