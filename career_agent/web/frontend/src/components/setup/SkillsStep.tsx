"use client";

import { useState } from "react";

import { Award, BadgeCheck, FolderGit2, Plus, Wrench } from "lucide-react";

import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import Field, { CONTROL_CLASSES } from "@/components/ui/Field";
import ConfirmButton from "@/components/setup/ConfirmButton";
import MultiValueInput from "@/components/setup/MultiValueInput";
import { SKILL_SUGGESTIONS } from "@/lib/suggestions";
import { isHttpsUrl, type AchievementEntry, type CertificationEntry, type ProfileDraft, type ProjectEntry } from "@/lib/profile";

// Task 15 step 4: skills, projects, certifications, achievements. Nothing is
// invented — every entry is typed by the user; URLs must be well-formed HTTPS.
export default function SkillsStep({ draft, onChange }: { draft: ProfileDraft; onChange: (draft: ProfileDraft) => void }) {
  return (
    <>
      <Card>
        <div className="flex items-center gap-2">
          <Wrench size={18} aria-hidden className="text-teal-700" />
          <h2 className="text-base font-semibold text-ink">Skills</h2>
        </div>
        <div className="mt-4">
          <MultiValueInput
            label="Skills and tools"
            values={draft.skills}
            suggestions={SKILL_SUGGESTIONS}
            onChange={(skills) => onChange({ ...draft, skills })}
            hint="Type to filter the local suggestions, or add your own — free text is always allowed."
            placeholder="e.g. Python"
          />
        </div>
      </Card>
      <ProjectsEditor draft={draft} onChange={onChange} />
      <CertificationsEditor draft={draft} onChange={onChange} />
      <AchievementsEditor draft={draft} onChange={onChange} />
    </>
  );
}

function urlError(value: string | null): string | null {
  if (value && !isHttpsUrl(value)) return "Link must be a well-formed HTTPS URL (https://…).";
  return null;
}

function ProjectsEditor({ draft, onChange }: { draft: ProfileDraft; onChange: (d: ProfileDraft) => void }) {
  const [editing, setEditing] = useState<number | null>(null);
  const [form, setForm] = useState<ProjectEntry>({ title: "", description: null, technologies: null, url: null });
  const [error, setError] = useState<string | null>(null);

  function save() {
    if (!form.title.trim()) {
      setError("Title is required.");
      return;
    }
    const linkError = urlError(form.url);
    if (linkError) {
      setError(linkError);
      return;
    }
    const entry: ProjectEntry = { title: form.title.trim(), description: form.description?.trim() || null, technologies: form.technologies?.trim() || null, url: form.url?.trim() || null };
    const projects = [...draft.projects];
    if (editing === -1) projects.push(entry);
    else if (editing !== null) projects[editing] = entry;
    onChange({ ...draft, projects });
    setEditing(null);
    setForm({ title: "", description: null, technologies: null, url: null });
    setError(null);
  }

  return (
    <Card>
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <FolderGit2 size={18} aria-hidden className="text-teal-700" />
          <h2 className="text-base font-semibold text-ink">Projects</h2>
        </div>
        {editing === null && (
          <Button variant="secondary" onClick={() => { setEditing(-1); setForm({ title: "", description: null, technologies: null, url: null }); setError(null); }}>
            <Plus size={15} aria-hidden />
            Add project
          </Button>
        )}
      </div>
      <EntryList items={draft.projects.map((p) => `${p.title}${p.technologies ? ` — ${p.technologies}` : ""}`)} onEdit={setEditing} onRemove={(i) => onChange({ ...draft, projects: draft.projects.filter((_, x) => x !== i) })} />
      {editing !== null && (
        <div className="mt-4 flex flex-col gap-3 rounded-lg border border-teal-600/40 bg-paper p-3">
          <h3 className="text-sm font-semibold text-ink">{editing === -1 ? "Add project" : "Edit project"}</h3>
          <Field label="Title" error={error}>
            <input aria-label="Project title" className={CONTROL_CLASSES} value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
          </Field>
          <Field label="Description (optional)">
            <textarea aria-label="Project description" className={CONTROL_CLASSES} rows={2} value={form.description ?? ""} onChange={(e) => setForm({ ...form, description: e.target.value || null })} />
          </Field>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Technologies (optional)">
              <input aria-label="Technologies" className={CONTROL_CLASSES} value={form.technologies ?? ""} onChange={(e) => setForm({ ...form, technologies: e.target.value || null })} />
            </Field>
            <Field label="Project / repository link (optional)" hint="Must be HTTPS.">
              <input aria-label="Project link" className={CONTROL_CLASSES} value={form.url ?? ""} onChange={(e) => setForm({ ...form, url: e.target.value || null })} />
            </Field>
          </div>
          <div className="flex items-center gap-2">
            <Button onClick={save}>{editing === -1 ? "Add project" : "Save project"}</Button>
            <Button variant="secondary" onClick={() => setEditing(null)}>Cancel</Button>
          </div>
        </div>
      )}
    </Card>
  );
}

function CertificationsEditor({ draft, onChange }: { draft: ProfileDraft; onChange: (d: ProfileDraft) => void }) {
  const [editing, setEditing] = useState<number | null>(null);
  const [form, setForm] = useState<CertificationEntry>({ title: "", issuer: null, issue_date: null, url: null });
  const [error, setError] = useState<string | null>(null);

  function save() {
    if (!form.title.trim()) {
      setError("Title is required.");
      return;
    }
    const linkError = urlError(form.url);
    if (linkError) {
      setError(linkError);
      return;
    }
    const entry: CertificationEntry = { title: form.title.trim(), issuer: form.issuer?.trim() || null, issue_date: form.issue_date?.trim() || null, url: form.url?.trim() || null };
    const certifications = [...draft.certifications];
    if (editing === -1) certifications.push(entry);
    else if (editing !== null) certifications[editing] = entry;
    onChange({ ...draft, certifications });
    setEditing(null);
    setForm({ title: "", issuer: null, issue_date: null, url: null });
    setError(null);
  }

  return (
    <Card>
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <BadgeCheck size={18} aria-hidden className="text-teal-700" />
          <h2 className="text-base font-semibold text-ink">Certifications</h2>
        </div>
        {editing === null && (
          <Button variant="secondary" onClick={() => { setEditing(-1); setForm({ title: "", issuer: null, issue_date: null, url: null }); setError(null); }}>
            <Plus size={15} aria-hidden />
            Add certification
          </Button>
        )}
      </div>
      <EntryList items={draft.certifications.map((c) => `${c.title}${c.issuer ? ` — ${c.issuer}` : ""}`)} onEdit={setEditing} onRemove={(i) => onChange({ ...draft, certifications: draft.certifications.filter((_, x) => x !== i) })} />
      {editing !== null && (
        <div className="mt-4 flex flex-col gap-3 rounded-lg border border-teal-600/40 bg-paper p-3">
          <h3 className="text-sm font-semibold text-ink">{editing === -1 ? "Add certification" : "Edit certification"}</h3>
          <Field label="Title" error={error}>
            <input aria-label="Certification title" className={CONTROL_CLASSES} value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
          </Field>
          <div className="grid gap-3 sm:grid-cols-3">
            <Field label="Issuer (optional)">
              <input aria-label="Issuer" className={CONTROL_CLASSES} value={form.issuer ?? ""} onChange={(e) => setForm({ ...form, issuer: e.target.value || null })} />
            </Field>
            <Field label="Issue date (optional)" hint="e.g. 2025-03">
              <input aria-label="Issue date" className={CONTROL_CLASSES} value={form.issue_date ?? ""} onChange={(e) => setForm({ ...form, issue_date: e.target.value || null })} />
            </Field>
            <Field label="Credential link (optional)" hint="Must be HTTPS.">
              <input aria-label="Credential link" className={CONTROL_CLASSES} value={form.url ?? ""} onChange={(e) => setForm({ ...form, url: e.target.value || null })} />
            </Field>
          </div>
          <div className="flex items-center gap-2">
            <Button onClick={save}>{editing === -1 ? "Add certification" : "Save certification"}</Button>
            <Button variant="secondary" onClick={() => setEditing(null)}>Cancel</Button>
          </div>
        </div>
      )}
    </Card>
  );
}

function AchievementsEditor({ draft, onChange }: { draft: ProfileDraft; onChange: (d: ProfileDraft) => void }) {
  const [editing, setEditing] = useState<number | null>(null);
  const [form, setForm] = useState<AchievementEntry>({ title: "", description: null, date: null, url: null });
  const [error, setError] = useState<string | null>(null);

  function save() {
    if (!form.title.trim()) {
      setError("Title is required.");
      return;
    }
    const linkError = urlError(form.url);
    if (linkError) {
      setError(linkError);
      return;
    }
    const entry: AchievementEntry = { title: form.title.trim(), description: form.description?.trim() || null, date: form.date?.trim() || null, url: form.url?.trim() || null };
    const achievements = [...draft.achievements];
    if (editing === -1) achievements.push(entry);
    else if (editing !== null) achievements[editing] = entry;
    onChange({ ...draft, achievements });
    setEditing(null);
    setForm({ title: "", description: null, date: null, url: null });
    setError(null);
  }

  return (
    <Card>
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Award size={18} aria-hidden className="text-teal-700" />
          <h2 className="text-base font-semibold text-ink">Achievements</h2>
        </div>
        {editing === null && (
          <Button variant="secondary" onClick={() => { setEditing(-1); setForm({ title: "", description: null, date: null, url: null }); setError(null); }}>
            <Plus size={15} aria-hidden />
            Add achievement
          </Button>
        )}
      </div>
      <EntryList items={draft.achievements.map((a) => a.title)} onEdit={setEditing} onRemove={(i) => onChange({ ...draft, achievements: draft.achievements.filter((_, x) => x !== i) })} />
      {editing !== null && (
        <div className="mt-4 flex flex-col gap-3 rounded-lg border border-teal-600/40 bg-paper p-3">
          <h3 className="text-sm font-semibold text-ink">{editing === -1 ? "Add achievement" : "Edit achievement"}</h3>
          <Field label="Title" error={error}>
            <input aria-label="Achievement title" className={CONTROL_CLASSES} value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
          </Field>
          <div className="grid gap-3 sm:grid-cols-3">
            <Field label="Date (optional)" hint="e.g. 2025-01">
              <input aria-label="Achievement date" className={CONTROL_CLASSES} value={form.date ?? ""} onChange={(e) => setForm({ ...form, date: e.target.value || null })} />
            </Field>
            <Field label="Evidence link (optional)" hint="Must be HTTPS.">
              <input aria-label="Evidence link" className={CONTROL_CLASSES} value={form.url ?? ""} onChange={(e) => setForm({ ...form, url: e.target.value || null })} />
            </Field>
          </div>
          <Field label="Description (optional)">
            <textarea aria-label="Achievement description" className={CONTROL_CLASSES} rows={2} value={form.description ?? ""} onChange={(e) => setForm({ ...form, description: e.target.value || null })} />
          </Field>
          <div className="flex items-center gap-2">
            <Button onClick={save}>{editing === -1 ? "Add achievement" : "Save achievement"}</Button>
            <Button variant="secondary" onClick={() => setEditing(null)}>Cancel</Button>
          </div>
        </div>
      )}
    </Card>
  );
}

function EntryList({ items, onEdit, onRemove }: { items: string[]; onEdit: (index: number) => void; onRemove: (index: number) => void }) {
  if (items.length === 0) return <p className="mt-2 text-sm text-slate-500">None yet — optional.</p>;
  return (
    <ul className="mt-3 flex flex-col gap-2">
      {items.map((label, index) => (
        <li key={`${label}-${index}`} className="flex items-center justify-between gap-2 rounded-lg border border-slate-200 bg-paper px-3 py-2">
          <p className="min-w-0 truncate text-sm font-medium text-ink">{label}</p>
          <div className="flex shrink-0 items-center gap-2">
            <Button variant="secondary" onClick={() => onEdit(index)}>Edit</Button>
            <ConfirmButton label="Remove" onConfirm={() => onRemove(index)} />
          </div>
        </li>
      ))}
    </ul>
  );
}
