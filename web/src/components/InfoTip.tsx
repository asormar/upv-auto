import { useEffect, useId, useRef, useState } from "react";

/**
 * A red «i» whose bubble explains why a day cannot be booked: it shows on
 * hover and on keyboard focus, and a tap pins it open (phones have no hover).
 * A tap elsewhere or Escape closes it.
 */
export function InfoTip({ text, label }: { text: string; label: string }) {
  const id = useId();
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    if (!open) return;
    const close = (event: Event) => {
      if (event instanceof KeyboardEvent ? event.key === "Escape" : !root.current?.contains(event.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener("pointerdown", close);
    document.addEventListener("keydown", close);
    return () => {
      document.removeEventListener("pointerdown", close);
      document.removeEventListener("keydown", close);
    };
  }, [open]);

  return (
    <span className="info" ref={root}>
      <button
        className="info__boton"
        type="button"
        aria-label={label}
        aria-describedby={id}
        aria-expanded={open}
        onClick={() => setOpen(!open)}
      >
        i
      </button>
      <span className="info__globo" role="tooltip" id={id}>
        {text}
      </span>
    </span>
  );
}
