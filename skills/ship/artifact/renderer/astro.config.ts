import mdx from "@astrojs/mdx";
import react from "@astrojs/react";
import tailwindcss from "@tailwindcss/vite";
import { defineConfig } from "astro/config";

export default defineConfig({
  // GitHub Pages serves a repo's site under /<repo>/.
  base: process.env["ARTIFACT_BASE"] ?? "/",
  integrations: [mdx(), react()],
  // Emits a/<slug>.html, which both hosts serve at /a/<slug> with no redirect.
  build: { format: "preserve" },
  vite: { plugins: [tailwindcss()] },
});
