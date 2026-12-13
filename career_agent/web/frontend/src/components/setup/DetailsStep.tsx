"use client";

import { useState } from "react";

import { GraduationCap, Plus } from "lucide-react";

import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import Field, { CONTROL_CLASSES } from "@/components/ui/Field";
import SuggestInput from "@/components/setup/SuggestInput";
import ConfirmButton from "@/components/setup/ConfirmButton";
import { INDIAN_CITIES } from "@/lib/suggestions";
import type { EducationEntry, ProfileDraft } from "@/lib/profile";

function emptyEducation(): EducationEntry {
  return { institution: "", degree: null, branch: null, start_year: null, end_year: null, grade: null };
}

// Task 15 step 2: basic details + education entries (add/edit/remove).
export default function DetailsStep({ draft, onChange }: { draft: ProfileDraft; onChange: (draft: ProfileDraft) => void }) {
  const [editing, setEditing] = useState<number | null>(null);
  const [form, setForm] = useState<EducationEntry>(emptyEducation());
  const [formError, setFormError] = useState<string | null>(null);

  function update<K extends keyof ProfileDraft>(key: K, value: ProfileDraft[K]) {
    onChange({ ...draft, [key]: value });
  }

  function startAdd() {
    setEditing(-1);
    setForm(emptyEducation());
    setFormError(null);
  }

  function startEdit(index: number) {
    setEditing(index);
    setForm({ ...draft.education[index] });
    setFormError(null);
  }

  function saveForm() {
    if (!form.institution.trim()) {
      setFormError("Institution is required.");
      return;
    }
    const entry: EducationEntry = {
      institution: form.institution.trim(),
      degree: form.degree?.trim() || null,
      branch: form.branch?.trim() || null,
      start_year: form.start_year?.trim() || null,
      end_year: form.end_year?.trim() || null,
      grade: form.grade?.trim() || null,
    };
    const education = [...draft.education];
    if (editing === -1) education.push(entry);
    else if (editing !== null) education[editing] = entry;
    update("education", education);
    setEditing(null);
    setForm(emptyEducation());
    setFormError(null);
  }

  return (
    <>
      <Card>
        <h2 className="text-base font-semibold text-ink">Basic details</h2>
        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          <Field label="Full name">
            <input aria-label="Full name" className={CONTROL_CLASSES} value={draft.full_name ?? ""} onChange={(e) => update("full_name", e.target.value || null)} />
          </Field>
          <SuggestInput
            label="Current location"
            value={draft.location ?? ""}
            suggestions={INDIAN_CITIES}
            onChange={(v) => update("location", v || null)}
            placeholder="e.g. Bengaluru"
            hint="Free text is always allowed; suggestions are local UI help only."
          />
          <Field label="Experience level" hint="Are you a fresher or experienced?">
            <div className="flex flex-wrap gap-2" role="radiogroup" aria-label="Experience level">
              {(["fresher", "experienced"] as const).map((level) => (
                <button
                  key={level}
                  type="button"
                  role="radio"
                  aria-checked={draft.experience_level === level}
                  onClick={() => update("experience_level", level)}
                  className={`min-h-11 rounded-lg border px-4 text-sm font-medium capitalize transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600 ${
                    draft.experience_level === level ? "border-teal-600 bg-teal-50 text-teal-900" : "border-slate-300 bg-card text-ink hover:bg-slate-50"
                  }`}
                >
                  {level}
                </button>
              ))}
            </div>
          </Field>
        </div>
      </Card>

      <Card>
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <GraduationCap size={18} aria-hidden className="text-teal-700" />
            <h2 className="text-base font-semibold text-ink">Education</h2>
          </div>
          {editing === null && (
            <Button variant="secondary" onClick={startAdd}>
              <Plus size={15} aria-hidden />
              Add education
            </Button>
          )}
        </div>
        {draft.education.length === 0 && editing === null && (
          <p className="mt-2 text-sm text-slate-500">No education entries yet — optional, add as many as you like.</p>
        )}
        <ul className="mt-3 flex flex-col gap-2">
          {draft.education.map((entry, index) => (
            <li key={index} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-paper px-3 py-2">
              <div className="min-w-0 flex-1 basis-48">
                <p className="truncate text-sm font-medium text-ink">{entry.institution}</p>
                <p className="truncate text-xs text-slate-500">
                  {[entry.degree, entry.branch, entry.start_year && `from ${entry.start_year}`, entry.end_year && `to ${entry.end_year}`, entry.grade].filter(Boolean).join(" · ") || "Details not filled"}
                </p>
              </div>
              <div className="flex shrink-0 items-center gap-2">
                <Button variant="secondary" onClick={() => startEdit(index)}>Edit</Button>
                <ConfirmButton label="Remove" onConfirm={() => update("education", draft.education.filter((_, i) => i !== index))} />
              </div>
            </li>
          ))}
        </ul>
        {editing !== null && (
          <form
            className="mt-4 flex flex-col gap-3 rounded-lg border border-teal-600/40 bg-paper p-3"
            onSubmit={(e) => {
              e.preventDefault();
              saveForm();
            }}
          >
            <h3 className="text-sm font-semibold text-ink">{editing === -1 ? "Add education" : "Edit education"}</h3>
            <Field label="Institution" error={formError}>
              <input aria-label="Institution" className={CONTROL_CLASSES} value={form.institution} onChange={(e) => setForm({ ...form, institution: e.target.value })} />
            </Field>
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="Degree (optional)">
                <input aria-label="Degree" className={CONTROL_CLASSES} value={form.degree ?? ""} onChange={(e) => setForm({ ...form, degree: e.target.value || null })} />
              </Field>
              <Field label="Branch / field (optional)">
                <input aria-label="Branch or field" className={CONTROL_CLASSES} value={form.branch ?? ""} onChange={(e) => setForm({ ...form, branch: e.target.value || null })} />
              </Field>
              <Field label="Start year (optional)" hint="4 digits, e.g. 2022">
                <input aria-label="Start year" className={CONTROL_CLASSES} value={form.start_year ?? ""} onChange={(e) => setForm({ ...form, start_year: e.target.value || null })} />
              </Field>
              <Field label="End / graduation year (optional)">
                <input aria-label="End year" className={CONTROL_CLASSES} value={form.end_year ?? ""} onChange={(e) => setForm({ ...form, end_year: e.target.value || null })} />
              </Field>
              <Field label="Grade / CGPA / marks (optional)">
                <input aria-label="Grade" className={CONTROL_CLASSES} value={form.grade ?? ""} onChange={(e) => setForm({ ...form, grade: e.target.value || null })} />
              </Field>
            </div>
            <div className="flex items-center gap-2">
              <Button type="submit">{editing === -1 ? "Add entry" : "Save entry"}</Button>
              <Button variant="secondary" type="button" onClick={() => setEditing(null)}>Cancel</Button>
            </div>
          </form>
        )}
      </Card>
    </>
  );
}
