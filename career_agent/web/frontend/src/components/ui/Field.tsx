import { cloneElement, isValidElement, useId, type ReactElement, type ReactNode } from "react";

// Shared form-control vocabulary: a real <label> associated with the control,
// plus hint and field-associated error wired through aria-describedby (and
// aria-invalid on the control when an error is shown).

export const CONTROL_CLASSES =
  "w-full rounded-lg border border-slate-300 bg-card p-3 text-sm text-ink placeholder:text-slate-400 transition-colors duration-150 focus:border-teal-600 focus:outline-none focus-visible:ring-2 focus-visible:ring-teal-600/30";

interface FieldProps {
  label: string;
  hint?: string;
  error?: string | null;
  children: ReactNode;
}

type ControlProps = {
  id?: string;
  "aria-invalid"?: boolean;
  "aria-describedby"?: string;
};

export default function Field({ label, hint, error, children }: FieldProps) {
  const autoId = useId();
  const messageId = `${autoId}-message`;
  let htmlFor = autoId;
  let control = children;
  if (isValidElement(children)) {
    const child = children as ReactElement<ControlProps>;
    const id = child.props.id ?? autoId;
    htmlFor = id;
    control = cloneElement(child, {
      id,
      "aria-invalid": error ? true : undefined,
      "aria-describedby": error || hint ? messageId : child.props["aria-describedby"],
    });
  }
  return (
    <div className="block">
      <label htmlFor={htmlFor} className="mb-1 block text-sm font-medium text-ink">
        {label}
      </label>
      {control}
      {error ? (
        <p id={messageId} role="alert" className="mt-1 text-xs text-red-600">
          {error}
        </p>
      ) : hint ? (
        <p id={messageId} className="mt-1 text-xs text-slate-500">
          {hint}
        </p>
      ) : null}
    </div>
  );
}
