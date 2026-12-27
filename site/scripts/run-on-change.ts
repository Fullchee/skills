import { sep } from "node:path";
import type { Plugin } from "vite";

// One save or git checkout touches several files; wait for the burst to end.
const DEBOUNCE_MS = 100;

export function runOnChange(paths: string[], run: () => void): Plugin {
  return {
    name: "run-on-change",
    apply: "serve",
    configureServer(server) {
      let timer: ReturnType<typeof setTimeout> | undefined;
      server.watcher.add(paths);
      server.watcher.on("all", (_event, file) => {
        if (!paths.some((path) => file === path || file.startsWith(path + sep))) return;
        clearTimeout(timer);
        timer = setTimeout(run, DEBOUNCE_MS);
      });
    },
  };
}
