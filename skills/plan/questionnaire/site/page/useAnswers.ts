import { useCallback, useEffect, useRef, useState } from "react";
import { putAnswer, putDone } from "#page/api.ts";
import type { AnswerPatch, Answers, Saved } from "#page/types.ts";

/**
 * Shows each answer at once and saves it behind the scenes, one request at a time per question.
 * An answer that fails to save stays on screen and in `unsaved` until a retry works, so no typed text is lost.
 */
export function useAnswers(saved: Saved) {
  const [answers, setAnswers] = useState<Answers>(saved.answers);
  const [doneAt, setDoneAt] = useState(saved.doneAt);
  const [hasFailed, setHasFailed] = useState(false);
  const unsaved = useRef(new Map<string, AnswerPatch>());
  const sending = useRef(new Map<string, Promise<void>>());

  const send = useCallback((id: string): Promise<void> => {
    const drain = async () => {
      let patch = unsaved.current.get(id);

      while (patch) {
        const { at } = await putAnswer(id, patch);

        // An edit made during the request replaced the map entry, and still has to go out.
        if (unsaved.current.get(id) === patch) unsaved.current.delete(id);
        setAnswers((prev) => ({ ...prev, [id]: { ...prev[id]!, at } }));
        patch = unsaved.current.get(id);
      }
    };

    const start = async () => {
      try {
        await drain();
        setHasFailed((failed) => failed && unsaved.current.size > 0);
      } catch {
        setHasFailed(true);
      } finally {
        sending.current.delete(id);
      }
    };

    const running = sending.current.get(id) ?? start();
    sending.current.set(id, running);

    return running;
  }, []);

  const save = useCallback(
    (id: string, patch: AnswerPatch) => {
      unsaved.current.set(id, { ...unsaved.current.get(id), ...patch });
      setAnswers((prev) => {
        const before = prev[id] ?? { value: null, note: "", at: "" };

        return { ...prev, [id]: { ...before, ...patch } };
      });
      void send(id);
    },
    [send],
  );

  /** Sends everything still unsaved; false when some of it failed again. */
  const saveAll = useCallback(async () => {
    await Promise.all([...unsaved.current.keys()].map((id) => send(id)));

    return unsaved.current.size === 0;
  }, [send]);

  const markDone = useCallback(async (done: boolean) => {
    const result = await putDone(done);
    setDoneAt(result.doneAt);
  }, []);

  useEffect(() => {
    const warn = (event: BeforeUnloadEvent) => {
      if (unsaved.current.size > 0) event.preventDefault();
    };

    window.addEventListener("beforeunload", warn);

    return () => window.removeEventListener("beforeunload", warn);
  }, []);

  return { answers, doneAt, hasFailed, save, saveAll, markDone };
}
