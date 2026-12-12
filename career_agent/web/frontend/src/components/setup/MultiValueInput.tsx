"use client";

import { useMemo, useState } from "react";

import { Plus, X } from "lucide-react";

import { CONTROL_CLASSES } from "@/components/ui/Field";
import { filterSuggestions } from "@/lib/suggestions";
import { hasDuplicate, normalizeText } from "@/lib/profile";

// Multi-value editor with chips and local suggestions (Task 15). Enter or the
// add button appends the typed value; duplicates (normalized, case-insensitive)
// and the optional maximum are enforced here as well as server-side.
interface MultiValueInputProps {
  label: string;
  values: string[];
  suggestions: readonly string[];
  onChange: (values: string[]) => void;
  max?: number;
  hint?: string;
  placeholder?: string;
}

export default function MultiValueInput({ label, values, suggestions, onChange, max, hint, placeholder }: MultiValueInputProps) {
  const [text, setText] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const [error, setError] = useState<string | null>(null);
  const listboxId = useMemo(() => `mv-${label.replace(/\s+/g, "-").toLowerCase()}-listbox`, [label]);

  const options = useMemo(() => filterSuggestions(suggestions, text, values), [suggestions, text, values]);

  function add(raw: string) {
    const value = normalizeText(raw);
    if (!value) return;
    if (hasDuplicate(values, value)) {
      setError(`"${value}" is already in your list.`);
      return;
    }
    if (max !== undefined && values.length >= max) {
      setError(`You can add at most ${max} entries here.`);
      return;
    }
    onChange([...values, value]);
    setText("");
    setError(null);
    setActive(-1);
  }

  function onKeyDown(event: React.KeyboardEvent<HTMLInputElement>) {
    if (event.key === "Enter" || event.key === ",") {
      event.preventDefault();
      if (open && active >= 0 && options[active]) add(options[active]);
      else add(text);
    } else if (event.key === "Backspace" && text === "" && values.length > 0) {
      onChange(values.slice(0, -1));
    } else if (event.key === "ArrowDown" && options.length > 0) {
      event.preventDefault();
      setOpen(true);
      setActive((a) => (a + 1) % options.length);
    } else if (event.key === "ArrowUp" && options.length > 0) {
      event.preventDefault();
      setOpen(true);
      setActive((a) => (a - 1 + options.length) % options.length);
    } else if (event.key === "Escape") {
      setOpen(false);
    }
  }

  return (
    <div className="block">
      <span className="mb-1 block text-sm font-medium text-ink" id={`${listboxId}-label`}>
        {label}
      </span>
      {values.length > 0 && (
        <ul className="mb-2 flex flex-wrap gap-2" aria-label={`${label} added`}>
          {values.map((value) => (
            <li key={value} className="flex min-h-11 items-center gap-1 rounded-full border border-slate-300 bg-card py-1 pl-3 pr-1 text-sm text-ink">
              {value}
              <button
                type="button"
                aria-label={`Remove ${value}`}
                onClick={() => onChange(values.filter((v) => v !== value))}
                className="flex min-h-11 min-w-11 items-center justify-center rounded-full text-slate-500 hover:bg-red-50 hover:text-red-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-600"
              >
                <X size={15} aria-hidden />
              </button>
            </li>
          ))}
        </ul>
      )}
      <div className="flex gap-2">
        <div className="relative flex-1">
          <input
            type="text"
            role="combobox"
            aria-expanded={open && options.length > 0}
            aria-controls={listboxId}
            aria-activedescendant={open && active >= 0 ? `${listboxId}-opt-${active}` : undefined}
            aria-labelledby={`${listboxId}-label`}
            aria-invalid={error ? true : undefined}
            aria-describedby={error || hint ? `${listboxId}-message` : undefined}
            aria-autocomplete="list"
            className={CONTROL_CLASSES}
            value={text}
            placeholder={placeholder ?? "Type and press Enter"}
            onChange={(e) => {
              setText(e.target.value);
              setOpen(true);
              setActive(-1);
              setError(null);
            }}
            onFocus={() => setOpen(true)}
            onBlur={() => setTimeout(() => setOpen(false), 120)}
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
                  id={`${listboxId}-opt-${index}`}
                  role="option"
                  aria-selected={index === active}
                  className={`min-h-11 cursor-pointer px-3 py-2.5 text-sm ${index === active ? "bg-teal-50 text-teal-900" : "text-ink"}`}
                  onMouseDown={(e) => {
                    e.preventDefault();
                    add(option);
                  }}
                  onMouseEnter={() => setActive(index)}
                >
                  {option}
                </li>
              ))}
            </ul>
          )}
        </div>
        <button
          type="button"
          onClick={() => add(text)}
          className="inline-flex min-h-11 items-center justify-center gap-1.5 self-start rounded-lg border border-slate-300 bg-card px-4 text-sm font-semibold text-ink transition-colors duration-150 hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600"
        >
          <Plus size={16} aria-hidden />
          Add
        </button>
      </div>
      {error ? (
        <p id={`${listboxId}-message`} role="alert" className="mt-1 text-xs text-red-600">{error}</p>
      ) : hint ? (
        <p id={`${listboxId}-message`} className="mt-1 text-xs text-slate-500">{hint}</p>
      ) : null}
    </div>
  );
}
