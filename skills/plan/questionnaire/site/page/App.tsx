import { useEffect, useState } from "react";
import { readQuestionnaire, readSaved } from "#page/api.ts";
import { QuestionnairePage } from "#page/QuestionnairePage.tsx";
import type { Questionnaire, Saved } from "#page/types.ts";

type Loaded = { questionnaire: Questionnaire; saved: Saved };

export function App() {
  const [loaded, setLoaded] = useState<Loaded | null>(null);
  const [hasFailed, setHasFailed] = useState(false);

  useEffect(() => {
    const load = async () => {
      try {
        const [questionnaire, saved] = await Promise.all([readQuestionnaire(), readSaved()]);
        document.title = questionnaire.title;
        setLoaded({ questionnaire, saved });
      } catch {
        setHasFailed(true);
      }
    };

    void load();
  }, []);

  if (loaded) return <QuestionnairePage {...loaded} />;

  return (
    <div className="wrap">
      <div className={`notice first ${hasFailed ? "warn" : ""}`} role="status">
        <span>{hasFailed ? "The questions didn't load. Check your connection." : "Loading questions…"}</span>
        {hasFailed && (
          <button type="button" className="link-btn" onClick={() => location.reload()}>
            Reload
          </button>
        )}
      </div>
    </div>
  );
}
