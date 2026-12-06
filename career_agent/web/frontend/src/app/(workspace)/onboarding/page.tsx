"use client";

import { useState } from "react";
import { FileText } from "lucide-react";

import SectionShell from "@/components/SectionShell";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import Field, { CONTROL_CLASSES } from "@/components/ui/Field";
import StatusChip from "@/components/ui/StatusChip";
import { saveOnboarding, saveProfile, saveResumeMetadata } from "@/lib/api";

const MAX_BYTES = 50 * 1024 * 1024;
const ACCEPTED_EXTS = [".pdf", ".docx"];
const ACCEPTED_MIMES = ["application/pdf", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"];
const ACCEPT_ATTR = ".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document";

// Client-side validation only. The file bytes never leave the browser.
function validateResumeFile(file: File): string | null {
  const name = file.name.toLowerCase();
  const extOk = ACCEPTED_EXTS.some((ext) => name.endsWith(ext));
  const mimeOk = file.type === "" || ACCEPTED_MIMES.includes(file.type);
  if (!extOk || !mimeOk) return "Unsupported file type. Accepted types: PDF (.pdf) and DOCX (.docx).";
  if (file.size === 0) return "The selected file is empty.";
  if (file.size > MAX_BYTES) return "The file is larger than the 50 MB limit.";
  return null;
}

// Deterministic local mock extraction — NOT real AI/PDF/DOCX parsing.
function mockExtract(fileName: string) {
  const base = fileName.replace(/\.[^.]+$/, "").replace(/[_-]+/g, " ");
  return {
    headline: `Mock-extracted headline from "${base}"`,
    location: "Mock-extracted location",
    goal: "",
    skills: "Mock-extracted skills (edit before saving)",
  };
}

export default function OnboardingPage() {
  const [fileError, setFileError] = useState<string | null>(null);
  const [metaSaved, setMetaSaved] = useState(false);
  const [metaBusy, setMetaBusy] = useState(false);
  const [headline, setHeadline] = useState("");
  const [location, setLocation] = useState("");
  const [goal, setGoal] = useState("");
  const [skills, setSkills] = useState("");
  const [profileSaved, setProfileSaved] = useState(false);
  const [profileBusy, setProfileBusy] = useState(false);
  const [answers, setAnswers] = useState({ role: "", mode: "", focus: "" });
  const [answersSaved, setAnswersSaved] = useState(false);
  const [answersBusy, setAnswersBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function onFileChange(event: React.ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;
    setError(null);
    const validationError = validateResumeFile(file);
    setFileError(validationError);
    if (validationError) return;

    setMetaBusy(true);
    try {
      await saveResumeMetadata({
        file_name: file.name,
        file_type: file.type || (file.name.toLowerCase().endsWith(".docx") ? ACCEPTED_MIMES[1] : ACCEPTED_MIMES[0]),
        size_bytes: file.size,
        extraction_status: "mock-extracted",
      });
      const extracted = mockExtract(file.name);
      setHeadline(extracted.headline);
      setLocation(extracted.location);
      setGoal(extracted.goal);
      setSkills(extracted.skills);
      setMetaSaved(true);
      setProfileSaved(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save resume metadata");
    } finally {
      setMetaBusy(false);
    }
  }

  async function onSaveProfile(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    setProfileBusy(true);
    try {
      await saveProfile({ headline, location, goal });
      setProfileSaved(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save profile");
    } finally {
      setProfileBusy(false);
    }
  }

  async function onSaveAnswers(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    setAnswersBusy(true);
    try {
      await saveOnboarding({
        answers: {
          target_role: answers.role,
          work_mode: answers.mode,
          preparation_focus: answers.focus,
        },
      });
      setAnswersSaved(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save answers");
    } finally {
      setAnswersBusy(false);
    }
  }

  return (
    <SectionShell
      title="Resume Onboarding"
      description="Select a resume, review the editable mock extraction, and answer three goal questions. Only file metadata is saved locally."
    >
      <Card>
        <h2 className="text-base font-semibold text-ink">1. Resume file</h2>
        <p className="mt-1 text-sm text-slate-500">
          Accepted: PDF (.pdf) and DOCX (.docx), maximum 50 MB. The file content is never uploaded, stored,
          logged, or sent to any backend, database, or model — only filename, type, and size are recorded.
        </p>
        <div className="mt-4">
          <Field label="Resume file" hint="PDF or DOCX, up to 50 MB." error={fileError}>
            <input
              aria-label="Resume file"
              type="file"
              accept={ACCEPT_ATTR}
              onChange={onFileChange}
              className="w-full rounded-lg border border-slate-300 bg-card p-3 text-sm text-ink file:mr-3 file:min-h-11 file:rounded-lg file:border-0 file:bg-teal-50 file:px-4 file:py-2 file:text-sm file:font-semibold file:text-teal-800 hover:file:bg-teal-100 focus:border-teal-600 focus:outline-none focus-visible:ring-2 focus-visible:ring-teal-600/30"
            />
          </Field>
        </div>
        <div className="mt-3 flex items-center gap-2">
          {metaBusy && <span role="status" className="text-sm text-slate-500">Saving metadata…</span>}
          {metaSaved && <StatusChip tone="positive">Saved locally — metadata only</StatusChip>}
        </div>
      </Card>

      <Card aria-label="Mock extraction review">
        <div className="flex items-center gap-2">
          <FileText size={18} aria-hidden className="text-teal-700" />
          <h2 className="text-base font-semibold text-ink">2. Review extraction</h2>
          <StatusChip tone="warning">Local mock extraction — not real parsing</StatusChip>
        </div>
        {!metaSaved && <p className="mt-2 text-sm text-slate-500">Select a valid resume file to see the editable mock-extracted fields.</p>}
        {metaSaved && (
          <form onSubmit={onSaveProfile} className="mt-4 flex flex-col gap-4">
            <Field label="Extracted skills (editable)">
              <input aria-label="Extracted skills" className={CONTROL_CLASSES} value={skills} onChange={(e) => setSkills(e.target.value)} />
            </Field>
            <Field label="Headline">
              <input aria-label="Headline" className={CONTROL_CLASSES} value={headline} onChange={(e) => setHeadline(e.target.value)} />
            </Field>
            <Field label="Location">
              <input aria-label="Location" className={CONTROL_CLASSES} value={location} onChange={(e) => setLocation(e.target.value)} />
            </Field>
            <Field label="Goal">
              <input aria-label="Goal" className={CONTROL_CLASSES} value={goal} onChange={(e) => setGoal(e.target.value)} />
            </Field>
            <div className="flex items-center gap-3">
              <Button type="submit" disabled={profileBusy}>
                {profileBusy ? "Saving…" : "Save profile"}
              </Button>
              {profileSaved && <StatusChip tone="positive">Profile saved</StatusChip>}
            </div>
          </form>
        )}
      </Card>

      <Card>
        <h2 className="text-base font-semibold text-ink">3. Goal questions</h2>
        <form onSubmit={onSaveAnswers} className="mt-4 flex flex-col gap-4">
          <Field label="Target role">
            <input aria-label="Target role" className={CONTROL_CLASSES} value={answers.role} onChange={(e) => setAnswers({ ...answers, role: e.target.value })} />
          </Field>
          <Field label="Preferred work mode">
            <input aria-label="Preferred work mode" className={CONTROL_CLASSES} placeholder="Remote, hybrid, or on-site" value={answers.mode} onChange={(e) => setAnswers({ ...answers, mode: e.target.value })} />
          </Field>
          <Field label="Preparation focus">
            <input aria-label="Preparation focus" className={CONTROL_CLASSES} placeholder="e.g. DSA, system design, portfolio" value={answers.focus} onChange={(e) => setAnswers({ ...answers, focus: e.target.value })} />
          </Field>
          <div className="flex items-center gap-3">
            <Button type="submit" disabled={answersBusy || !answers.role.trim()}>
              {answersBusy ? "Saving…" : "Save answers"}
            </Button>
            {answersSaved && <StatusChip tone="positive">Answers saved</StatusChip>}
          </div>
        </form>
      </Card>

      {error && (
        <Card>
          <p role="alert" className="text-sm text-red-600">{error}</p>
        </Card>
      )}
    </SectionShell>
  );
}
