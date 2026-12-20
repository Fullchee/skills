import { useSyncExternalStore } from "react";

export type Route = { page: "overview" } | { page: "map" } | { page: "skill"; name: string };

export function parseRoute(hash: string): Route {
  const skill = /^#\/skill\/([\w-]+)$/.exec(hash);
  if (skill) return { page: "skill", name: skill[1] };
  if (hash === "#/map") return { page: "map" };
  return { page: "overview" };
}

function subscribe(onChange: () => void): () => void {
  window.addEventListener("hashchange", onChange);
  return () => window.removeEventListener("hashchange", onChange);
}

export function useRoute(): Route {
  const hash = useSyncExternalStore(subscribe, () => window.location.hash);
  return parseRoute(hash);
}
