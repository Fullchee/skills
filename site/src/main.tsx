import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { MapPage } from "./SkillMap";
import { Overview } from "./Overview";
import { useRoute } from "./route";
import { Sidebar } from "./Sidebar";
import { SkillPage } from "./SkillPage";
import "./styles.css";

function App() {
  const route = useRoute();
  const [query, setQuery] = useState("");

  useEffect(() => {
    if (route.page !== "skill") document.title = route.page === "map" ? "Skill map · Skills" : "Skills";
  }, [route.page]);

  return (
    <div className="app">
      <Sidebar route={route} query={query} onQuery={setQuery} />
      <main>
        {route.page === "overview" && <Overview />}
        {route.page === "map" && <MapPage />}
        {route.page === "skill" && <SkillPage name={route.name} />}
      </main>
    </div>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
