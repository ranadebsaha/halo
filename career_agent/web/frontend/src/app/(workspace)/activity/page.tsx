"use client";

import { useEffect, useState } from "react";

import Link from "next/link";

import { Activity, History, Lightbulb, Trash2 } from "lucide-react";

import SectionShell from "@/components/SectionShell";

import Button from "@/components/ui/Button";

import Card from "@/components/ui/Card";

import Field, { CONTROL_CLASSES } from "@/components/ui/Field";

import StatusChip from "@/components/ui/StatusChip";

import {
  addApplication,
  deleteApplication,
  dismissProfileSuggestion,
  getActivity,
  listApplications,
  updateApplicationStatus,
} from "@/lib/api";

import type { ApplicationRecord, ApplicationStatus } from "@/lib/api";

import { formatWhen, type ActivityFeed } from "@/lib/activity";

const STATUSES: { value: ApplicationStatus; label: string; tone: "positive" | "warning" | "neutral" }[] = [
  { value: "applied", label: "Applied", tone: "neutral" },
  { value: "shortlisted", label: "Shortlisted", tone: "warning" },
  { value: "coding-test", label: "Coding Test", tone: "warning" },
  { value: "interview", label: "Interview Scheduled", tone: "warning" },
  { value: "selected", label: "Selected/Offer/Winner", tone: "positive" },
  { value: "rejected", label: "Rejected", tone: "neutral" },
];

function statusMeta(status: string): { label: string; tone: "positive" | "warning" | "neutral" } {
  return STATUSES.find((s) => s.value === status) ?? { label: status, tone: "neutral" };
}

function isValidHttpsUrl(value: string): boolean {
  try {
    const parsed = new URL(value);
    return parsed.protocol === "https:" && Boolean(parsed.hostname);
  } catch {
    return false;
  }
}

export default function ActivityTrackerPage() {
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [applications, setApplications] = useState<ApplicationRecord[]>([]);

  const [title, setTitle] = useState("");
  const [organization, setOrganization] = useState("");
  const [status, setStatus] = useState<ApplicationStatus>("applied");
  const [url, setUrl] = useState("");
  const [date, setDate] = useState("");
  const [errors, setErrors] = useState<{ title?: string; organization?: string; url?: string }>({});
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [confirmId, setConfirmId] = useState<number | null>(null);
  const [statusBusyId, setStatusBusyId] = useState<number | null>(null);

  // Task 20: the derived history and suggestions load alongside the tracker.
  // Their failure is reported in their own cards and never blocks the tracker.
  const [feed, setFeed] = useState<ActivityFeed | null>(null);
  const [feedLoading, setFeedLoading] = useState(true);
  const [feedError, setFeedError] = useState<string | null>(null);
  const [dismissingId, setDismissingId] = useState<string | null>(null);
  const [suggestionError, setSuggestionError] = useState<string | null>(null);

  async function loadFeed() {
    try {
      const next = await getActivity();
      setFeed(next);
      setFeedError(null);
    } catch (err) {
      setFeedError(err instanceof Error ? err.message : "Could not load your activity history.");
    } finally {
      setFeedLoading(false);
    }
  }

  async function onDismissSuggestion(suggestionId: string) {
    setSuggestionError(null);
    setDismissingId(suggestionId);
    try {
      await dismissProfileSuggestion(suggestionId);
      await loadFeed();
    } catch (err) {
      setSuggestionError(err instanceof Error ? err.message : "Could not dismiss that suggestion.");
    } finally {
      setDismissingId(null);
    }
  }

  useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        const savedApps = await listApplications();
        if (cancelled) return;
        setApplications(savedApps);
      } catch (err) {
        if (!cancelled) setLoadError(err instanceof Error ? err.message : "Could not load your tracker.");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    load();
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    void loadFeed();
  }, []);

  async function onAdd(event: React.FormEvent) {
    event.preventDefault();
    const nextErrors: typeof errors = {};
    if (!title.trim()) nextErrors.title = "Give the application a title.";
    if (!organization.trim()) nextErrors.organization = "Name the organization or event.";
    if (url.trim() && !isValidHttpsUrl(url.trim())) nextErrors.url = "Enter a full HTTPS URL, e.g. https://example.com/page.";
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) return;
    setError(null);
    setSaved(false);
    setBusy(true);
    try {
      await addApplication({
        title: title.trim(),
        organization: organization.trim(),
        status,
        url: url.trim(),
        date: date.trim(),
      });
      setApplications(await listApplications());
      setTitle("");
      setOrganization("");
      setUrl("");
      setDate("");
      setStatus("applied");
      setSaved(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save the application.");
    } finally {
      setBusy(false);
    }
  }

  async function onStatusChange(id: number, nextStatus: ApplicationStatus) {
    setError(null);
    setStatusBusyId(id);
    try {
      await updateApplicationStatus(id, nextStatus);
      setApplications(await listApplications());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update the status.");
    } finally {
      setStatusBusyId(null);
    }
  }

  async function onRemove(id: number) {
    setError(null);
    try {
      await deleteApplication(id);
      setApplications(await listApplications());
      setConfirmId(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not remove the record.");
      setConfirmId(null);
    }
  }

  if (loading) {
    return (
      <SectionShell title="Activity Tracker" description="Loading your applications and events…">
        <p role="status" className="text-sm text-slate-500">Loading your tracker…</p>
      </SectionShell>
    );
  }

  return (
    <SectionShell
      title="Activity Tracker"
      description="Track your applications and event participation. Statuses are your own records — a selection here is what unlocks Social Drafts."
    >
      <Card aria-label="Add an application or participation">
        <div className="flex items-center gap-2">
          <Activity size={18} aria-hidden className="text-teal-700" />
          <h2 className="text-base font-semibold text-ink">Add an application</h2>
        </div>
        <form onSubmit={onAdd} className="mt-4 flex flex-col gap-4">
          <Field label="Title" error={errors.title ?? null}>
            <input
              aria-label="Application title"
              className={CONTROL_CLASSES}
              value={title}
              placeholder="e.g. Graduate Software Engineer"
              onChange={(e) => setTitle(e.target.value)}
            />
          </Field>
          <Field label="Organization or event" error={errors.organization ?? null}>
            <input
              aria-label="Organization or event"
              className={CONTROL_CLASSES}
              value={organization}
              placeholder="e.g. Acme, or Hackathon 2026"
              onChange={(e) => setOrganization(e.target.value)}
            />
          </Field>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Status">
              <select
                aria-label="Status"
                className={CONTROL_CLASSES}
                value={status}
                onChange={(e) => setStatus(e.target.value as ApplicationStatus)}
              >
                {STATUSES.map((s) => (
                  <option key={s.value} value={s.value}>
                    {s.label}
                  </option>
                ))}
              </select>
            </Field>
            <Field label="Date (optional)" hint="e.g. 2026-12-20">
              <input
                aria-label="Date"
                className={CONTROL_CLASSES}
                value={date}
                placeholder="YYYY-MM-DD"
                onChange={(e) => setDate(e.target.value)}
              />
            </Field>
          </div>
          <Field label="URL (optional)" hint="HTTPS only." error={errors.url ?? null}>
            <input
              aria-label="Application URL"
              className={CONTROL_CLASSES}
              value={url}
              placeholder="https://…"
              inputMode="url"
              onChange={(e) => setUrl(e.target.value)}
            />
          </Field>
          <div className="flex items-center gap-3">
            <Button type="submit" disabled={busy}>
              {busy ? "Saving…" : "Add to tracker"}
            </Button>
            {saved && <StatusChip tone="positive">Saved</StatusChip>}
          </div>
          {error && <p role="alert" className="text-sm text-red-600">{error}</p>}
        </form>
      </Card>

      <Card aria-label="Tracked applications">
        <h2 className="text-base font-semibold text-ink">Tracked applications</h2>
        {loadError && (
          <p role="alert" className="mt-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
            {loadError}
          </p>
        )}
        {applications.length === 0 ? (
          <p className="mt-2 text-sm text-slate-500">Nothing tracked yet. Add your first application above.</p>
        ) : (
          <ul className="mt-3 flex flex-col gap-2" aria-label="Tracked applications list">
            {applications.map((app) => {
              const meta = statusMeta(app.status);
              return (
                <li
                  key={app.id}
                  className="flex min-h-11 flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-paper px-3 py-2"
                >
                  <span className="min-w-0">
                    <span className="block truncate text-sm font-medium text-ink">{app.title}</span>
                    <span className="mt-0.5 block text-xs text-slate-500">
                      {app.organization}
                      {app.date ? ` · ${app.date}` : ""}
                    </span>
                    {app.url && (
                      <a
                        href={app.url}
                        target="_blank"
                        rel="noreferrer"
                        className="mt-0.5 inline-block text-xs font-medium text-teal-700 underline hover:text-teal-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600"
                      >
                        Application link
                      </a>
                    )}
                  </span>
                  <span className="flex shrink-0 items-center gap-2">
                    <StatusChip tone={meta.tone}>{meta.label}</StatusChip>
                    <select
                      aria-label={`Change status of ${app.title}`}
                      className="min-h-11 rounded-lg border border-slate-300 bg-card px-2 text-sm text-ink focus:border-teal-600 focus:outline-none focus-visible:ring-2 focus-visible:ring-teal-600/30 disabled:opacity-50"
                      value={app.status}
                      disabled={statusBusyId === app.id}
                      onChange={(e) => void onStatusChange(app.id, e.target.value as ApplicationStatus)}
                    >
                      {STATUSES.map((s) => (
                        <option key={s.value} value={s.value}>
                          {s.label}
                        </option>
                      ))}
                    </select>
                    {confirmId === app.id ? (
                      <span className="flex items-center gap-2">
                        <button
                          type="button"
                          aria-label={`Confirm remove ${app.title}`}
                          className="min-h-11 rounded-lg bg-red-600 px-3 text-sm font-semibold text-white transition-colors duration-150 hover:bg-red-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-600"
                          onClick={() => void onRemove(app.id)}
                        >
                          Confirm remove
                        </button>
                        <button
                          type="button"
                          aria-label={`Keep ${app.title}`}
                          className="min-h-11 rounded-lg border border-slate-300 bg-card px-3 text-sm font-semibold text-ink transition-colors duration-150 hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600"
                          onClick={() => setConfirmId(null)}
                        >
                          Keep
                        </button>
                      </span>
                    ) : (
                      <button
                        type="button"
                        aria-label={`Remove ${app.title}`}
                        className="flex min-h-11 min-w-11 items-center justify-center rounded-lg text-red-700 transition-colors duration-150 hover:bg-red-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-600"
                        onClick={() => setConfirmId(app.id)}
                      >
                        <Trash2 size={16} aria-hidden />
                      </button>
                    )}
                  </span>
                </li>
              );
            })}
          </ul>
        )}
      </Card>

      <Card aria-label="Career activity history">
        <div className="flex items-center gap-2">
          <History size={18} aria-hidden className="text-teal-700" />
          <h2 className="text-base font-semibold text-ink">Career activity history</h2>
        </div>
        <p className="mt-1 text-xs text-slate-500">
          Everything below is derived from records you saved: diagnostics, applications, roadmap actions,
          tracked learning and events, and profile reviews. Newest first.
        </p>
        {feedLoading ? (
          <p className="mt-3 text-sm text-slate-500">Loading your history…</p>
        ) : feedError ? (
          <p role="alert" className="mt-3 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
            {feedError}
          </p>
        ) : !feed || feed.entries.length === 0 ? (
          <p className="mt-3 text-sm text-slate-500">
            No recorded history yet. Add an application above, run a diagnostic, or track an action and it
            appears here.
          </p>
        ) : (
          <>
            <ul className="mt-3 flex flex-col gap-2" aria-label="Activity history list">
              {feed.entries.map((entry) => (
                <li key={entry.id} className="rounded-lg border border-slate-200 bg-paper px-3 py-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <StatusChip tone="neutral">{entry.kind_label}</StatusChip>
                    <span className="text-xs text-slate-500">{formatWhen(entry.occurred_at)}</span>
                  </div>
                  <p className="mt-1 text-sm font-medium text-ink">{entry.title}</p>
                  <p className="mt-0.5 text-xs text-slate-600">{entry.detail}</p>
                  <p className="mt-1 flex flex-wrap items-center gap-3 text-xs">
                    <Link
                      href={entry.href}
                      className="font-medium text-teal-700 underline hover:text-teal-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600"
                    >
                      Open the workflow
                    </Link>
                    {entry.source_url && entry.source_title && (
                      <a
                        href={entry.source_url}
                        target="_blank"
                        rel="noreferrer"
                        className="font-medium text-teal-700 underline hover:text-teal-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600"
                      >
                        {entry.source_title}
                      </a>
                    )}
                  </p>
                </li>
              ))}
            </ul>
            {feed.timeline_total > feed.entries.length && (
              <p className="mt-2 text-xs text-slate-500">
                Showing the newest {feed.entries.length} of {feed.timeline_total} recorded entries.
              </p>
            )}
          </>
        )}
      </Card>

      <Card aria-label="Profile update suggestions">
        <div className="flex items-center gap-2">
          <Lightbulb size={18} aria-hidden className="text-teal-700" />
          <h2 className="text-base font-semibold text-ink">Profile update suggestions</h2>
        </div>
        {feedLoading ? (
          <p className="mt-2 text-sm text-slate-500">Loading suggestions…</p>
        ) : feedError ? (
          <p className="mt-2 text-sm text-slate-500">Suggestions need your activity history to load.</p>
        ) : !feed || feed.suggestions.length === 0 ? (
          <p className="mt-2 text-sm text-slate-500">
            Nothing to suggest right now. Finishing a tracked action or a roadmap step creates a suggestion
            here.
          </p>
        ) : (
          <ul className="mt-3 flex flex-col gap-2" aria-label="Profile update suggestions list">
            {feed.suggestions.map((suggestion) => (
              <li key={suggestion.id} className="rounded-lg border border-slate-200 bg-paper px-3 py-2">
                <div className="flex flex-wrap items-center gap-2">
                  <StatusChip tone="warning">{suggestion.field_label}</StatusChip>
                  <span className="text-xs text-slate-500">{formatWhen(suggestion.occurred_at)}</span>
                </div>
                <p className="mt-1 text-sm font-medium text-ink">{suggestion.proposed_value}</p>
                <p className="mt-0.5 text-xs text-slate-600">{suggestion.evidence}</p>
                <p className="mt-0.5 text-xs text-slate-500">{suggestion.reason}</p>
                <div className="mt-2 flex flex-wrap items-center gap-2">
                  <Link
                    href="/profile"
                    className="inline-flex min-h-11 items-center text-sm font-medium text-teal-700 underline hover:text-teal-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600"
                  >
                    Review in profile editor
                  </Link>
                  <Button
                    type="button"
                    variant="secondary"
                    aria-label={`Dismiss suggestion ${suggestion.proposed_value}`}
                    disabled={dismissingId === suggestion.id}
                    onClick={() => void onDismissSuggestion(suggestion.id)}
                  >
                    {dismissingId === suggestion.id ? "Dismissing…" : "Dismiss"}
                  </Button>
                </div>
              </li>
            ))}
          </ul>
        )}
        {feed && (
          <p className="mt-3 text-xs text-slate-500">
            {feed.suggestions_note}
            {feed.suggestions_dismissed > 0 ? ` ${feed.suggestions_dismissed} dismissed.` : ""}
          </p>
        )}
        {suggestionError && (
          <p role="alert" className="mt-2 text-sm text-red-600">
            {suggestionError}
          </p>
        )}
      </Card>
    </SectionShell>
  );
}
