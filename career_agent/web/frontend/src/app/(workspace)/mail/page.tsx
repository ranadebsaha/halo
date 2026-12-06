"use client";

import { useEffect, useState } from "react";

import { Mail, Trash2 } from "lucide-react";

import SectionShell from "@/components/SectionShell";

import SourceContextPanel from "@/components/SourceContextPanel";

import Button from "@/components/ui/Button";

import Card from "@/components/ui/Card";

import Field, { CONTROL_CLASSES } from "@/components/ui/Field";

import StatusChip from "@/components/ui/StatusChip";

import {
  deleteMailTriageRecord,
  listMailTriageRecords,
  saveMailTriageRecord,
  triageMail,
} from "@/lib/api";

import type { MailTriageRecord } from "@/lib/api";

import type { MailTriageResponse } from "@/lib/types";

const STATUS_TONE: Record<string, "positive" | "warning" | "neutral"> = {
  "Selected/Offer/Winner": "positive",
  Shortlisted: "warning",
  "Coding Test": "warning",
  "Interview Scheduled": "warning",
  Applied: "neutral",
  Rejected: "neutral",
};

const ACTIONABLE = new Set(["Shortlisted", "Coding Test", "Interview Scheduled"]);

export default function MailPage() {
  const [message, setMessage] = useState("");
  const [sourceContext, setSourceContext] = useState("");
  const [reference, setReference] = useState("");
  const [result, setResult] = useState<MailTriageResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [records, setRecords] = useState<MailTriageRecord[]>([]);
  const [saveBusy, setSaveBusy] = useState(false);
  const [saved, setSaved] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [confirmId, setConfirmId] = useState<number | null>(null);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        const saved = await listMailTriageRecords();
        if (cancelled) return;
        setRecords(saved);
      } catch (err) {
        if (!cancelled) setLoadError(err instanceof Error ? err.message : "Could not load your triage records.");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    load();
    return () => {
      cancelled = true;
    };
  }, []);

  async function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const response = await triageMail({ message, source_context: sourceContext });
      setResult(response);
      setSaved(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Request failed");
    } finally {
      setBusy(false);
    }
  }

  async function onSaveResult() {
    if (!result) return;
    setSaveError(null);
    setSaved(false);
    setSaveBusy(true);
    try {
      await saveMailTriageRecord({
        status: result.status,
        evidence: result.evidence,
        message_ref: reference.trim(),
      });
      setRecords(await listMailTriageRecords());
      setSaved(true);
    } catch (err) {
      setSaveError(err instanceof Error ? err.message : "Could not save the triage record.");
    } finally {
      setSaveBusy(false);
    }
  }

  async function onRemove(id: number) {
    setSaveError(null);
    try {
      await deleteMailTriageRecord(id);
      setRecords(await listMailTriageRecords());
      setConfirmId(null);
    } catch (err) {
      setSaveError(err instanceof Error ? err.message : "Could not remove the record.");
      setConfirmId(null);
    }
  }

  if (loading) {
    return (
      <SectionShell title="Email Triage" description="Loading your saved triage records…">
        <p role="status" className="text-sm text-slate-500">Loading…</p>
      </SectionShell>
    );
  }

  return (
    <SectionShell
      title="Email Triage"
      description="Paste recruiter or organizer mail to classify it. Actionable statuses include a 48-hour preparation checklist. Gmail OAuth is out of scope — paste the message manually; no mailbox is connected."
    >
      <div className="flex min-w-0 flex-col gap-6">
        <Card>
          <form onSubmit={onSubmit} className="flex flex-col gap-4">
            <Field label="Message">
              <textarea
                aria-label="Message"
                className={CONTROL_CLASSES}
                rows={6}
                placeholder="Paste the recruiter or organizer mail."
                value={message}
                onChange={(event) => setMessage(event.target.value)}
              />
            </Field>
            <Field label="Reference (optional)" hint="e.g. the sender or subject, so the saved record is identifiable.">
              <input
                aria-label="Reference"
                className={CONTROL_CLASSES}
                value={reference}
                placeholder="e.g. Acme recruiting — interview invite"
                onChange={(e) => setReference(e.target.value)}
              />
            </Field>
            <SourceContextPanel value={sourceContext} onChange={setSourceContext} />
            <Button type="submit" disabled={busy || !message.trim() || !sourceContext.trim()}>
              {busy ? "Classifying…" : "Classify"}
            </Button>
            {error && <p role="alert" className="text-sm text-red-600">{error}</p>}
          </form>
        </Card>

        <Card aria-label="Triage result" className="flex flex-col gap-4">
          <h2 className="text-sm font-semibold text-ink">Triage result</h2>
          {!result && <p className="text-sm text-slate-500">The classification appears here.</p>}
          {result && (
            <>
              <p className="text-sm text-ink">
                Status: <StatusChip tone={STATUS_TONE[result.status] ?? "neutral"}>{result.status}</StatusChip>
              </p>
              <div>
                <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">Evidence</h3>
                <ul className="mt-1 list-disc space-y-1 pl-5 text-sm text-ink">
                  {result.evidence.map((item, index) => (
                    <li key={index}>{item}</li>
                  ))}
                </ul>
              </div>
              {result.checklist_48h && (
                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">48-hour checklist</h3>
                  <ul className="mt-1 list-decimal space-y-1 pl-5 text-sm text-ink">
                    {result.checklist_48h.map((item, index) => (
                      <li key={index}>{item}</li>
                    ))}
                  </ul>
                </div>
              )}
              <div className="flex items-center gap-3 border-t border-slate-200 pt-4">
                <Button type="button" variant="secondary" onClick={() => void onSaveResult()} disabled={saveBusy}>
                  {saveBusy ? "Saving…" : "Save triage record"}
                </Button>
                {saved && <StatusChip tone="positive">Record saved</StatusChip>}
              </div>
              {saveError && <p role="alert" className="text-sm text-red-600">{saveError}</p>}
            </>
          )}
        </Card>
      </div>

      <Card aria-label="Saved triage records">
        <div className="flex items-center gap-2">
          <Mail size={18} aria-hidden className="text-teal-700" />
          <h2 className="text-base font-semibold text-ink">Saved triage records</h2>
        </div>
        {loadError && (
          <p role="alert" className="mt-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
            {loadError}
          </p>
        )}
        {records.length === 0 ? (
          <p className="mt-2 text-sm text-slate-500">
            No triage records saved yet. Classify a message above and save it to track it here.
          </p>
        ) : (
          <ul className="mt-3 flex flex-col gap-3" aria-label="Saved triage records list">
            {records.map((record) => (
              <li key={record.id} className="rounded-lg border border-slate-200 bg-paper p-3">
                <div className="flex min-h-11 flex-wrap items-center justify-between gap-2">
                  <p className="text-sm font-medium text-ink">{record.message_ref || "Untitled message"}</p>
                  <span className="flex items-center gap-2">
                    <StatusChip tone={STATUS_TONE[record.status] ?? "neutral"}>{record.status}</StatusChip>
                    {confirmId === record.id ? (
                      <span className="flex items-center gap-2">
                        <button
                          type="button"
                          aria-label={`Confirm remove record ${record.message_ref || record.id}`}
                          className="min-h-11 rounded-lg bg-red-600 px-3 text-sm font-semibold text-white transition-colors duration-150 hover:bg-red-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-600"
                          onClick={() => void onRemove(record.id)}
                        >
                          Confirm remove
                        </button>
                        <button
                          type="button"
                          aria-label={`Keep record ${record.message_ref || record.id}`}
                          className="min-h-11 rounded-lg border border-slate-300 bg-card px-3 text-sm font-semibold text-ink transition-colors duration-150 hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600"
                          onClick={() => setConfirmId(null)}
                        >
                          Keep
                        </button>
                      </span>
                    ) : (
                      <button
                        type="button"
                        aria-label={`Remove record ${record.message_ref || record.id}`}
                        className="flex min-h-11 min-w-11 items-center justify-center rounded-lg text-red-700 transition-colors duration-150 hover:bg-red-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-600"
                        onClick={() => setConfirmId(record.id)}
                      >
                        <Trash2 size={16} aria-hidden />
                      </button>
                    )}
                  </span>
                </div>
                <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-slate-600">
                  {record.evidence.map((item, index) => (
                    <li key={index}>{item}</li>
                  ))}
                </ul>
                {ACTIONABLE.has(record.status) && (
                  <p className="mt-2 text-xs text-slate-500">
                    Actionable status — the 48-hour checklist from classification applies.
                  </p>
                )}
                {record.status === "Selected/Offer/Winner" && (
                  <p className="mt-2 text-xs text-slate-500">
                    Recorded selection — Social Drafts are now available in the Social Drafts section.
                  </p>
                )}
              </li>
            ))}
          </ul>
        )}
      </Card>
    </SectionShell>
  );
}
