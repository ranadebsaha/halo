"use client";

import { useState } from "react";

import { Briefcase, Plus } from "lucide-react";

import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import Field, { CONTROL_CLASSES } from "@/components/ui/Field";
import ConfirmButton from "@/components/setup/ConfirmButton";
import type { ExperienceEntry, ProfileDraft } from "@/lib/profile";

function emptyExperience(kind: "employment" | "internship"): ExperienceEntry {
  return { kind, organization: "", role: "", location: null, start_date: null, end_date: null, is_current: false, description: null };
}

// Task 15 step 3: employment + internships. Fresher users may simply have no
// entries — that is valid and never an error.
export default function ExperienceStep({ draft, onChange }: { draft: ProfileDraft; onChange: (draft: ProfileDraft) => void }) {
  const [editing, setEditing] = useState<number | null>(null);
  const [form, setForm] = useState<ExperienceEntry>(emptyExperience("employment"));
  const [formError, setFormError] = useState<string | null>(null);

  function startAdd(kind: "employment" | "internship") {
    setEditing(-1);
    setForm(emptyExperience(kind));
    setFormError(null);
  }

  function startEdit(index: number) {
    setEditing(index);
    setForm({ ...draft.experience[index] });
    setFormError(null);
  }

  function saveForm() {
    if (!form.organization.trim() || !form.role.trim()) {
      setFormError("Organization and role are required.");
      return;
    }
    const entry: ExperienceEntry = {
      ...form,
      organization: form.organization.trim(),
      role: form.role.trim(),
      location: form.location?.trim() || null,
      start_date: form.start_date?.trim() || null,
      end_date: form.is_current ? null : form.end_date?.trim() || null,
      description: form.description?.trim() || null,
    };
    const experience = [...draft.experience];
    if (editing === -1) experience.push(entry);
    else if (editing !== null) experience[editing] = entry;
    onChange({ ...draft, experience });
    setEditing(null);
    setForm(emptyExperience("employment"));
    setFormError(null);
  }

  return (
    <Card>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Briefcase size={18} aria-hidden className="text-teal-700" />
          <h2 className="text-base font-semibold text-ink">Experience & internships</h2>
        </div>
        {editing === null && (
          <div className="flex flex-wrap gap-2">
            <Button variant="secondary" onClick={() => startAdd("employment")}>
              <Plus size={15} aria-hidden />
              Add experience
            </Button>
            <Button variant="secondary" onClick={() => startAdd("internship")}>
              <Plus size={15} aria-hidden />
              Add internship
            </Button>
          </div>
        )}
      </div>
      <p className="mt-1 text-sm text-slate-500">
        Optional. If you are a fresher, just continue — having no entries here is perfectly valid.
      </p>
      <ul className="mt-3 flex flex-col gap-2">
        {draft.experience.map((entry, index) => (
          <li key={index} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-paper px-3 py-2">
            <div className="min-w-0 flex-1 basis-48">
              <p className="truncate text-sm font-medium text-ink">
                {entry.role} · {entry.organization}
                <span className="ml-2 text-xs font-normal uppercase tracking-wide text-slate-500">{entry.kind}</span>
              </p>
              <p className="truncate text-xs text-slate-500">
                {[entry.start_date, entry.is_current ? "present" : entry.end_date, entry.location].filter(Boolean).join(" · ") || "Dates not set"}
              </p>
            </div>
            <div className="flex shrink-0 items-center gap-2">
              <Button variant="secondary" onClick={() => startEdit(index)}>Edit</Button>
              <ConfirmButton label="Remove" onConfirm={() => onChange({ ...draft, experience: draft.experience.filter((_, i) => i !== index) })} />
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
          <h3 className="text-sm font-semibold text-ink">{editing === -1 ? `Add ${form.kind}` : "Edit entry"}</h3>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Organization" error={formError}>
              <input aria-label="Organization" className={CONTROL_CLASSES} value={form.organization} onChange={(e) => setForm({ ...form, organization: e.target.value })} />
            </Field>
            <Field label="Role / title">
              <input aria-label="Role or title" className={CONTROL_CLASSES} value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })} />
            </Field>
            <Field label="Location (optional)">
              <input aria-label="Location" className={CONTROL_CLASSES} value={form.location ?? ""} onChange={(e) => setForm({ ...form, location: e.target.value || null })} />
            </Field>
            <Field label="Start date (optional)" hint="e.g. 2024-06">
              <input aria-label="Start date" className={CONTROL_CLASSES} value={form.start_date ?? ""} onChange={(e) => setForm({ ...form, start_date: e.target.value || null })} />
            </Field>
            <Field label="End date (optional)">
              <input aria-label="End date" className={CONTROL_CLASSES} value={form.end_date ?? ""} disabled={form.is_current} onChange={(e) => setForm({ ...form, end_date: e.target.value || null })} />
            </Field>
            <Field label="Currently active">
              <label className="flex min-h-11 items-center gap-2 text-sm text-ink">
                <input
                  type="checkbox"
                  className="h-5 w-5 accent-teal-700"
                  checked={form.is_current}
                  onChange={(e) => setForm({ ...form, is_current: e.target.checked, end_date: e.target.checked ? null : form.end_date })}
                />
                I currently work here
              </label>
            </Field>
          </div>
          <Field label="Description (optional)">
            <textarea aria-label="Description" className={CONTROL_CLASSES} rows={3} value={form.description ?? ""} onChange={(e) => setForm({ ...form, description: e.target.value || null })} />
          </Field>
          <div className="flex items-center gap-2">
            <Button type="submit">{editing === -1 ? "Add entry" : "Save entry"}</Button>
            <Button variant="secondary" type="button" onClick={() => setEditing(null)}>Cancel</Button>
          </div>
        </form>
      )}
    </Card>
  );
}
