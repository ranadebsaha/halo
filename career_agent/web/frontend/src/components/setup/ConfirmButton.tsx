"use client";

import { useEffect, useRef, useState } from "react";

// Two-step destructive confirmation: the first click arms the button, the
// second click within the window confirms. Keyboard accessible like a normal
// button; the pending state is announced through the label change.
export default function ConfirmButton({ label, confirmLabel = "Click again to confirm", onConfirm }: { label: string; confirmLabel?: string; onConfirm: () => void }) {
  const [armed, setArmed] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => () => {
    if (timer.current) clearTimeout(timer.current);
  }, []);

  function onClick() {
    if (armed) {
      if (timer.current) clearTimeout(timer.current);
      setArmed(false);
      onConfirm();
      return;
    }
    setArmed(true);
    timer.current = setTimeout(() => setArmed(false), 4000);
  }

  return (
    <button
      type="button"
      aria-label={armed ? `${label} — ${confirmLabel}` : label}
      onClick={onClick}
      className={`inline-flex min-h-11 items-center justify-center rounded-lg px-3 py-2 text-xs font-semibold transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 ${
        armed
          ? "bg-red-600 text-white hover:bg-red-700 focus-visible:ring-red-600"
          : "border border-red-200 bg-card text-red-700 hover:bg-red-50 focus-visible:ring-red-600"
      }`}
    >
      {armed ? confirmLabel : label}
    </button>
  );
}
