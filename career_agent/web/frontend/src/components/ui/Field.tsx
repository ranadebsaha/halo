import type { ReactNode } from "react";

// Shared form-control vocabulary: visible label, control, hint, field-associated error.
export const CONTROL_CLASSES =
  "w-full rounded-lg border border-slate-300 bg-card p-3 text-sm text-ink placeholder:text-slate-400 transition-colors duration-150 focus:border-teal-600 focus:outline-none focus-visible:ring-2 focus-visible:ring-teal-600/30";

interface FieldProps {
  label: string;
  hint?: string;
  error?: string | null;
  children: ReactNode;
}

export default function Field({ label, hint, error, children }: FieldProps) {
  return (
    <div className="block">
      <span className="mb-1 block text-sm font-medium text-ink">{label}</span>
      {children}
      {error ? (
        <p role="alert" className="mt-1 text-xs text-red-600">
          {error}
        </p>
      ) : hint ? (
        <p className="mt-1 text-xs text-slate-500">{hint}</p>
      ) : null}
    </div>
  );
}
