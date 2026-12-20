import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Relative base: GitHub Pages serves the site under /skills/.
// The bundle holds every skill's full text, so it is larger than the default warning size.
export default defineConfig({ base: "./", plugins: [react()], build: { chunkSizeWarningLimit: 1500 } });
