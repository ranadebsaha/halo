"use client";

import { useEffect, useRef, useState } from "react";

import { FileText, FileX, ShieldCheck, TriangleAlert } from "lucide-react";

import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import Field from "@/components/ui/Field";
import StatusChip from "@/components/ui/StatusChip";
import { ApiError, deleteResumeExtraction, uploadResume } from "@/lib/api";
import type { ResumeMetadataRecord } from "@/lib/api";
import type { ResumeExtraction } from "@/lib/profile";

const MAX_BYTES = 10 * 1024 * 1024; // 10 MB, enforced again server-side while streaming
const ACCEPTED_EXTS = [".pdf", ".docx"];
const ACCEPTED_MIMES = ["application/pdf", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"];
const ACCEPT_ATTR = ".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document";

type Stage = "idle" | "uploading" | "reading" | "extracting" | "ready";

const STAGE_LABELS: Record<Exclude<Stage, "idle" | "ready">, string> = {
  uploading: "Uploading…",
  reading: "Reading resume…",
  extracting: "Extracting profile details…",
};

// Browser-side pre-validation only; the server re-validates extension, MIME,
// signature, and the 10 MB cap while streaming.
function validateResumeFile(file: File): string | null {
  const name = file.name.toLowerCase();
  const extOk = ACCEPTED_EXTS.some((ext) => name.endsWith(ext));
  const mimeOk = file.type === "" || ACCEPTED_MIMES.includes(file.type);
  if (!extOk || !mimeOk) return "Unsupported file type. Accepted types: PDF (.pdf) and DOCX (.docx).";
  if (file.size === 0) return "The selected file is empty.";
  if (file.size > MAX_BYTES) return "The file is larger than the 10 MB limit.";
  return null;
}

interface ResumeStepProps {
  resume: ResumeMetadataRecord | null;
  extraction: ResumeExtraction | null;
  accountName: string;
  onExtracted: (extraction: ResumeExtraction) => void;
  onRemoved: () => void;
}

// Task 16 step 1: resume-first with secure ingestion. The file is uploaded to the
// authenticated endpoint, which extracts text locally and returns only a
// server-owned structured draft. Raw text is never shown or stored.
export default function ResumeStep({ resume, extraction, accountName, onExtracted, onRemoved }: ResumeStepProps) {
  const [fileError, setFileError] = useState<string | null>(null);
  const [stage, setStage] = useState<Stage>("idle");
  const [error, setError] = useState<{ message: string; code?: string } | null>(null);
  const [nameMismatch, setNameMismatch] = useState(false);
  const [nameDismissed, setNameDismissed] = useState(false);
  const [busy, setBusy] = useState(false);
  const lastFile = useRef<File | null>(null);
  const timers = useRef<ReturnType<typeof setTimeout>[]>([]);

  useEffect(() => () => {
    timers.current.forEach(clearTimeout);
  }, []);

  function clearTimers() {
    timers.current.forEach(clearTimeout);
    timers.current = [];
  }

  async function runUpload(file: File) {
    setBusy(true);
    setError(null);
    setFileError(null);
    setNameMismatch(false);
    setStage("uploading");
    // The single request performs reading + extraction server-side; the stage
    // labels describe that pipeline while it is in flight.
    timers.current.push(setTimeout(() => setStage((s) => (s === "uploading" ? "reading" : s)), 250));
    timers.current.push(setTimeout(() => setStage((s) => (s === "reading" ? "extracting" : s)), 800));
    try {
      const result = await uploadResume(file);
      clearTimers();
      setStage("ready");
      setNameMismatch(Boolean(result.name_mismatch));
      onExtracted(result);
    } catch (err) {
      clearTimers();
      setStage("idle");
      const apiError = err instanceof ApiError ? err : null;
      setError({ message: err instanceof Error ? err.message : "Could not process the resume.", code: apiError?.code });
    } finally {
      setBusy(false);
    }
  }

  async function onFileChange(event: React.ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;
    const validationError = validateResumeFile(file);
    setFileError(validationError);
    if (validationError) {
      event.target.value = "";
      return;
    }
    lastFile.current = file;
    await runUpload(file);
    event.target.value = "";
  }

  async function onRemove() {
    setBusy(true);
    setError(null);
    try {
      await deleteResumeExtraction();
      setStage("idle");
      setNameMismatch(false);
      onRemoved();
    } catch (err) {
      setError({ message: err instanceof Error ? err.message : "Could not remove the resume." });
    } finally {
      setBusy(false);
    }
  }

  const extractedCount = extraction
    ? Object.values(extraction.fields).reduce((n, f) => n + (Array.isArray(f) ? f.length : f.value ? 1 : 0), 0)
    : 0;

  return (
    <Card>
      <div className="flex items-center gap-2">
        <FileText size={18} aria-hidden className="text-teal-700" />
        <h2 className="text-base font-semibold text-ink">Resume (optional)</h2>
      </div>
      <p className="mt-1 flex items-start gap-2 text-sm text-slate-500">
        <ShieldCheck size={16} aria-hidden className="mt-0.5 shrink-0 text-teal-700" />
        Upload a PDF or DOCX resume (up to 10 MB), or continue without one. The file is processed on the server
        and only the extracted profile fields are kept for your review — the raw file and raw text are never stored.
      </p>
      <div className="mt-4">
        <Field label="Resume file" hint="PDF or DOCX, up to 10 MB." error={fileError}>
          <input
            aria-label="Resume file"
            type="file"
            accept={ACCEPT_ATTR}
            onChange={onFileChange}
            disabled={busy}
            className="w-full rounded-lg border border-slate-300 bg-card p-3 text-sm text-ink file:mr-3 file:min-h-11 file:rounded-lg file:border-0 file:bg-teal-50 file:px-4 file:py-2 file:text-sm file:font-semibold file:text-teal-800 hover:file:bg-teal-100 focus:border-teal-600 focus:outline-none focus-visible:ring-2 focus-visible:ring-teal-600/30"
          />
        </Field>
      </div>

      {stage !== "idle" && stage !== "ready" && (
        <p role="status" className="mt-3 text-sm text-slate-500">{STAGE_LABELS[stage]}</p>
      )}

      {stage === "ready" && extraction && (
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <StatusChip tone="positive">Ready for review</StatusChip>
          <span className="text-xs text-slate-500">
            {extractedCount} field{extractedCount === 1 ? "" : "s"} from {extraction.resume.file_name}
            {extraction.mock ? " (mock extraction — live model not contacted)" : ""}
          </span>
        </div>
      )}

      {nameMismatch && !nameDismissed && (
        <div role="alert" className="mt-3 flex flex-col gap-2 rounded-lg border border-amber-600/40 bg-amber-50 p-3">
          <p className="flex items-start gap-2 text-sm text-amber-800">
            <TriangleAlert size={16} aria-hidden className="mt-0.5 shrink-0" />
            The name parsed from the resume differs from your account name ({accountName}). Please confirm this
            resume is yours before relying on the extracted details. A name match is never identity verification.
          </p>
          <div>
            <Button variant="secondary" onClick={() => setNameDismissed(true)}>
              It is my resume — continue
            </Button>
          </div>
        </div>
      )}

      {error && (
        <div role="alert" className="mt-3 flex flex-col gap-2 rounded-lg border border-red-200 bg-red-50 p-3">
          <p className="text-sm text-red-700">{error.message}</p>
          <div className="flex flex-wrap gap-2">
            {lastFile.current && (
              <Button variant="secondary" onClick={() => lastFile.current && void runUpload(lastFile.current)} disabled={busy}>
                Retry
              </Button>
            )}
            <Button variant="secondary" onClick={() => { setError(null); setFileError(null); }} disabled={busy}>
              Replace resume
            </Button>
            <Button variant="secondary" onClick={() => setError(null)}>
              Continue manually
            </Button>
          </div>
        </div>
      )}

      {resume && (
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <StatusChip tone={extraction ? "positive" : "warning"}>
            {extraction ? "Resume processed — ready for review" : "Resume on file — no extraction yet"}
          </StatusChip>
          <span className="text-xs text-slate-500">{resume.file_name}</span>
          <Button variant="secondary" onClick={onRemove} disabled={busy}>
            <FileX size={15} aria-hidden />
            Remove
          </Button>
        </div>
      )}
    </Card>
  );
}
