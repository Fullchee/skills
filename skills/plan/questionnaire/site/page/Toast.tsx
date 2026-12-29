import { useEffect, useState } from "react";

export type ToastMessage = { text: string; seq: number };

/** The live region stays mounted: screen readers skip text that arrives with its region. */
export function Toast({ message }: { message: ToastMessage | null }) {
  const [hiddenSeq, setHiddenSeq] = useState<number | null>(null);

  useEffect(() => {
    const timer = message ? setTimeout(() => setHiddenSeq(message.seq), 4500) : undefined;

    return () => clearTimeout(timer);
  }, [message]);

  const shown = message && message.seq !== hiddenSeq;

  return (
    <div className={shown ? "toast" : "sr-only"} role="status">
      {shown ? message.text : ""}
    </div>
  );
}
