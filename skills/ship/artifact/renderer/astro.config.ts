import mdx from "@astrojs/mdx";
import react from "@astrojs/react";
import tailwindcss from "@tailwindcss/vite";
import { defineConfig } from "astro/config";

export default defineConfig({
  integrations: [mdx(), react()],
  // Emits a/<slug>.html, which Cloudflare serves at /a/<slug> with no redirect.
  build: { format: "file" },
  vite: { plugins: [tailwindcss()] },
});
