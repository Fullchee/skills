---
name: playbook
description: Good practices per project type (Cloudflare Worker, Next.js site, PWA, Expo app, Android Kotlin app, macOS Swift app, Orca plugin). Use when starting a new project, when a repo's AGENTS.md names a playbook, or when adding a lesson that holds for a whole project type.
argument-hint: "[project type]"
---

# Playbook

One page of practices per project type, in [playbooks/](playbooks). Read only the pages the project needs.

| Project | Page |
| --- | --- |
| Any project | [every-project.md](playbooks/every-project.md) |
| Bun and TypeScript backend on Cloudflare | [cloudflare-worker.md](playbooks/cloudflare-worker.md) |
| Public content site on Next.js and Vercel | [nextjs-site.md](playbooks/nextjs-site.md) |
| Installable web app | [pwa.md](playbooks/pwa.md) |
| Expo or React Native app | [expo-react-native.md](playbooks/expo-react-native.md) |
| Android app in Kotlin | [android-kotlin-app.md](playbooks/android-kotlin-app.md) |
| macOS app in Swift | [macos-swift-app.md](playbooks/macos-swift-app.md) |
| Orca plugin | [orca-plugin.md](playbooks/orca-plugin.md) |

- **New project**: follow [new-project.md](playbooks/new-project.md).
- **"Proven in `<repo>`"** means that `https://github.com/Fullchee/<repo>` uses the practice. Copy from there. "Untried" means that no repo uses it yet.

## Add a lesson

Edit the page in a checkout of `Fullchee/skills`, under `skills/plan/playbook/playbooks/`, and push it. Never edit the installed plugin copy: the next update overwrites it.

`Fullchee/skills` is public. Write the lesson as a general rule, and name only public repos. For a private repo, write "proven" with no name.
