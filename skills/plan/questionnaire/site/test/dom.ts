import { GlobalRegistrator } from "@happy-dom/global-registrator";

GlobalRegistrator.register({ url: "https://x.test/q/token" });

// happy-dom fires hashchange after history.replaceState; browsers do not.
window.addEventListener("hashchange", (event) => event.stopImmediatePropagation());
