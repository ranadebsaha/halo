"use client";

import { useId, useMemo, useRef, useState } from "react";

import { CONTROL_CLASSES } from "@/components/ui/Field";
import { filterSuggestions } from "@/lib/suggestions";

// Accessible single-value input with local suggestions (Task 15). Free text is
// always allowed — suggestions are UI assistance, never a restriction. Keyboard:
// ArrowUp/Down move through options, Enter selects, Escape closes the listbox.
interface SuggestInputProps {
  label: string;
  value: string;
  suggestions: readonly string[];
  onChange: (value: string) => void;
  placeholder?: string;
  hint?: string;
  error?: string | null;
  required?: boolean;
}

export default function SuggestInput({ label, value, suggestions, onChange, placeholder, hint, error, required }: SuggestInputProps) {
  const baseId = useId();
  const listboxId = `${baseId}-listbox`;
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const rootRef = useRef<HTMLDivElement>(null);

  const options = useMemo(() => {
    const filtered = filterSuggestions(suggestions, value);
    // Explicit free-text escape hatch ("Other") whenever the typed text is not an exact catalog hit.
    const exact = suggestions.some((s) => s.toLowerCase() === value.trim().toLowerCase());
    if (value.trim() && !exact) filtered.push(`Other: ${value.trim()}`);
    return filtered;
  }, [suggestions, value]);

  function choose(option: string) {
    onChange(option.startsWith("Other: ") ? option.slice("Other: ".length) : option);
    setOpen(false);
    setActive(-1);
  }

  function onKeyDown(event: React.KeyboardEvent<HTMLInputElement>) {
    if (event.key === "ArrowDown" && options.length > 0) {
      event.preventDefault();
      setOpen(true);
      setActive((a) => (a + 1) % options.length);
    } else if (event.key === "ArrowUp" && options.length > 0) {
      event.preventDefault();
      setOpen(true);
      setActive((a) => (a - 1 + options.length) % options.length);
    } else if (event.key === "Enter" && open && active >= 0 && options[active]) {
      event.preventDefault();
      choose(options[active]);
    } else if (event.key === "Escape") {
      setOpen(false);
      setActive(-1);
    }
  }

  const describedBy = `${baseId}-message`;

  return (
    <div className="block" ref={rootRef}>
      <label htmlFor={baseId} className="mb-1 block text-sm font-medium text-ink">
        {label}
        {required ? <span className="text-red-600"> *</span> : null}
      </label>
      <div className="relative">
        <input
          id={baseId}
          type="text"
          role="combobox"
          aria-expanded={open && options.length > 0}
          aria-controls={listboxId}
          aria-activedescendant={open && active >= 0 ? `${baseId}-opt-${active}` : undefined}
          aria-invalid={error ? true : undefined}
          aria-describedby={error || hint ? describedBy : undefined}
          aria-autocomplete="list"
          className={CONTROL_CLASSES}
          value={value}
          placeholder={placeholder}
          onChange={(e) => {
            onChange(e.target.value);
            setOpen(true);
            setActive(-1);
          }}
          onFocus={() => setOpen(true)}
          onBlur={() => {
            // Delay so a click on an option registers first.
            setTimeout(() => setOpen(false), 120);
          }}
          onKeyDown={onKeyDown}
        />
        {open && options.length > 0 && (
          <ul
            id={listboxId}
            role="listbox"
            aria-label={`${label} suggestions`}
            className="absolute z-20 mt-1 max-h-56 w-full overflow-auto rounded-lg border border-slate-200 bg-card py-1 shadow-card"
          >
            {options.map((option, index) => (
              <li
                key={option}
                id={`${baseId}-opt-${index}`}
                role="option"
                aria-selected={index === active}
                className={`min-h-11 cursor-pointer px-3 py-2.5 text-sm ${index === active ? "bg-teal-50 text-teal-900" : "text-ink"}`}
                onMouseDown={(e) => {
                  e.preventDefault();
                  choose(option);
                }}
                onMouseEnter={() => setActive(index)}
              >
                {option}
              </li>
            ))}
          </ul>
        )}
      </div>
      {error ? (
        <p id={describedBy} role="alert" className="mt-1 text-xs text-red-600">{error}</p>
      ) : hint ? (
        <p id={describedBy} className="mt-1 text-xs text-slate-500">{hint}</p>
      ) : null}
    </div>
  );
}
