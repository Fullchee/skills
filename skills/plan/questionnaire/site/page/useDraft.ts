import { useEffect, useLayoutEffect, useRef, useState } from "react";
import type { ChangeEvent } from "react";

const PAUSE_MS = 900;

/** A text input's local draft: commits once per typing pause or on blur, and follows `saved` while unfocused. */
export function useDraft(saved: string, commit: (text: string) => void) {
  const [draft, setDraft] = useState(saved);
  const focused = useRef(false);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const latest = useRef({ saved, commit, draft });

  useLayoutEffect(() => {
    latest.current = { saved, commit, draft };
  });

  useEffect(() => {
    if (!focused.current) setDraft(saved);
  }, [saved]);

  const flush = () => {
    if (timer.current) clearTimeout(timer.current);
    timer.current = null;
    const text = latest.current.draft.trim();

    if (text !== latest.current.saved) latest.current.commit(text);
  };

  useEffect(
    () => () => {
      if (timer.current) flush();
    },
    [],
  );

  return {
    value: draft,
    onChange: (event: ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => {
      setDraft(event.target.value);
      latest.current.draft = event.target.value;

      if (timer.current) clearTimeout(timer.current);
      timer.current = setTimeout(flush, PAUSE_MS);
    },
    onFocus: () => {
      focused.current = true;
    },
    onBlur: () => {
      focused.current = false;
      flush();
    },
  };
}
