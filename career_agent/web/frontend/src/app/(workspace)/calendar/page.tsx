"use client";

import { useEffect, useState } from "react";

import { CalendarDays, ExternalLink, Trash2 } from "lucide-react";

import SectionShell from "@/components/SectionShell";

import SourceContextPanel from "@/components/SourceContextPanel";

import Button from "@/components/ui/Button";

import Card from "@/components/ui/Card";

import Field, { CONTROL_CLASSES } from "@/components/ui/Field";

import StatusChip from "@/components/ui/StatusChip";

import {
  addEvent,
  createCalendar,
  deleteEvent,
  icsDownloadUrl,
  icsUrlForEvent,
  listEvents,
  listSources,
} from "@/lib/api";

import type { CalendarResponse } from "@/lib/types";

import type { EventRecord, SourceRecord } from "@/lib/api";

const EMPTY_EVENT = {
  title: "",
  start: "",
  end: "",
  location: "",
  reminder_minutes: 1440,
  url: "",
  notes: "",
};

export default function CalendarPage() {
  const [event, setEvent] = useState(EMPTY_EVENT);
  const [sourceContext, setSourceContext] = useState("");
  const [result, setResult] = useState<CalendarResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [sources, setSources] = useState<SourceRecord[]>([]);
  const [events, setEvents] = useState<EventRecord[]>([]);
  const [eventSourceId, setEventSourceId] = useState<number | "">("");
  const [saveBusy, setSaveBusy] = useState(false);
  const [saved, setSaved] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [confirmEventId, setConfirmEventId] = useState<number | null>(null);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        const [savedSources, savedEvents] = await Promise.all([listSources(), listEvents()]);
        if (cancelled) return;
        setSources(savedSources);
        setEvents(savedEvents);
      } catch (err) {
        if (!cancelled) setLoadError(err instanceof Error ? err.message : "Could not load your saved events.");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    load();
    return () => {
      cancelled = true;
    };
  }, []);

  async function onSubmit(formEvent: React.FormEvent) {
    formEvent.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const response = await createCalendar({ event, source_context: sourceContext });
      setResult(response);
      setSaved(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Request failed");
    } finally {
      setBusy(false);
    }
  }

  async function onSaveEvent() {
    if (!result) return;
    setSaveError(null);
    setSaved(false);
    setSaveBusy(true);
    try {
      await addEvent({
        title: result.event.title,
        start: result.event.start,
        end: result.event.end,
        location: result.event.location,
        url: result.event.url,
        reminder_minutes: result.event.reminder_minutes,
        source_id: eventSourceId || null,
      });
      setEvents(await listEvents());
      setSaved(true);
    } catch (err) {
      setSaveError(err instanceof Error ? err.message : "Could not save the event.");
    } finally {
      setSaveBusy(false);
    }
  }

  async function onRemoveEvent(id: number) {
    setSaveError(null);
    try {
      await deleteEvent(id);
      setEvents(await listEvents());
      setConfirmEventId(null);
    } catch (err) {
      setSaveError(err instanceof Error ? err.message : "Could not remove the event.");
      setConfirmEventId(null);
    }
  }

  function updateField(field: keyof typeof EMPTY_EVENT, value: string) {
    setEvent((current) => ({
      ...current,
      [field]: field === "reminder_minutes" ? Number(value) : value,
    }));
  }

  if (loading) {
    return (
      <SectionShell title="Calendar" description="Loading your saved events…">
        <p role="status" className="text-sm text-slate-500">Loading…</p>
      </SectionShell>
    );
  }

  return (
    <SectionShell
      title="Calendar"
      description="Build a strict JSON calendar payload for an application or event, download it as .ics, and save it to your workspace."
    >
      <div className="flex min-w-0 flex-col gap-6">
        <Card>
          <form onSubmit={onSubmit} className="flex flex-col gap-4">
            <Field label="Title">
              <input
                aria-label="Title"
                className={CONTROL_CLASSES}
                value={event.title}
                onChange={(e) => updateField("title", e.target.value)}
              />
            </Field>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Start">
                <input
                  aria-label="Start"
                  type="datetime-local"
                  className={CONTROL_CLASSES}
                  value={event.start}
                  onChange={(e) => updateField("start", e.target.value)}
                />
              </Field>
              <Field label="End">
                <input
                  aria-label="End"
                  type="datetime-local"
                  className={CONTROL_CLASSES}
                  value={event.end}
                  onChange={(e) => updateField("end", e.target.value)}
                />
              </Field>
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Location">
                <input
                  aria-label="Location"
                  className={CONTROL_CLASSES}
                  value={event.location}
                  onChange={(e) => updateField("location", e.target.value)}
                />
              </Field>
              <Field label="Reminder (minutes before)">
                <input
                  aria-label="Reminder (minutes before)"
                  type="number"
                  min={0}
                  className={CONTROL_CLASSES}
                  value={event.reminder_minutes}
                  onChange={(e) => updateField("reminder_minutes", e.target.value)}
                />
              </Field>
            </div>
            <Field label="URL">
              <input
                aria-label="URL"
                className={CONTROL_CLASSES}
                value={event.url}
                onChange={(e) => updateField("url", e.target.value)}
              />
            </Field>
            <Field label="Notes">
              <textarea
                aria-label="Notes"
                className={CONTROL_CLASSES}
                rows={3}
                value={event.notes}
                onChange={(e) => updateField("notes", e.target.value)}
              />
            </Field>
            <SourceContextPanel value={sourceContext} onChange={setSourceContext} />
            <Button
              type="submit"
              disabled={busy || !event.title.trim() || !event.start || !event.end || !sourceContext.trim()}
            >
              {busy ? "Building…" : "Build calendar payload"}
            </Button>
            {error && <p role="alert" className="text-sm text-red-600">{error}</p>}
          </form>
        </Card>

        <Card aria-label="Calendar payload" className="flex flex-col gap-4">
          <h2 className="text-sm font-semibold text-ink">Calendar payload</h2>
          {!result && <p className="text-sm text-slate-500">The JSON payload appears here.</p>}
          {result && (
            <>
              <pre className="overflow-x-auto rounded-lg bg-slate-50 p-4 font-mono text-xs text-ink">
                {JSON.stringify(result.event, null, 2)}
              </pre>
              <a
                href={icsDownloadUrl(result.ics_url)}
                download="rds-career-atlas-event.ics"
                className="inline-flex min-h-11 items-center justify-center self-start rounded-lg bg-emerald-600 px-4 py-2.5 text-sm font-semibold text-white transition-colors duration-150 hover:bg-emerald-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600 focus-visible:ring-offset-2 focus-visible:ring-offset-paper"
              >
                Download .ics
              </a>
              <div className="flex flex-col gap-3 border-t border-slate-200 pt-4">
                <Field label="Link to a saved source (optional)" hint="Grounds the event in one of your user-supplied sources.">
                  <select
                    aria-label="Event source"
                    className={CONTROL_CLASSES}
                    value={eventSourceId}
                    onChange={(e) => setEventSourceId(e.target.value === "" ? "" : Number(e.target.value))}
                  >
                    <option value="">No source</option>
                    {sources.map((source) => (
                      <option key={source.id} value={source.id}>
                        {source.title} ({source.kind})
                      </option>
                    ))}
                  </select>
                </Field>
                <div className="flex items-center gap-3">
                  <Button type="button" variant="secondary" onClick={() => void onSaveEvent()} disabled={saveBusy}>
                    {saveBusy ? "Saving…" : "Save event to workspace"}
                  </Button>
                  {saved && <StatusChip tone="positive">Event saved</StatusChip>}
                </div>
                {saveError && <p role="alert" className="text-sm text-red-600">{saveError}</p>}
              </div>
            </>
          )}
        </Card>
      </div>

      <Card aria-label="Saved events">
        <div className="flex items-center gap-2">
          <CalendarDays size={18} aria-hidden className="text-teal-700" />
          <h2 className="text-base font-semibold text-ink">Saved events</h2>
        </div>
        {loadError && (
          <p role="alert" className="mt-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
            {loadError}
          </p>
        )}
        {events.length === 0 ? (
          <p className="mt-2 text-sm text-slate-500">
            No events saved yet. Build a payload above and save it to keep it here.
          </p>
        ) : (
          <ul className="mt-3 flex flex-col gap-2" aria-label="Saved events list">
            {events.map((savedEvent) => (
              <li
                key={savedEvent.id}
                className="flex min-h-11 flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-paper px-3 py-2"
              >
                <span className="min-w-0">
                  <span className="block truncate text-sm font-medium text-ink">{savedEvent.title}</span>
                  <span className="mt-0.5 block text-xs text-slate-500">
                    {savedEvent.start} → {savedEvent.end}
                    {savedEvent.location ? ` · ${savedEvent.location}` : ""}
                  </span>
                  {savedEvent.source_id && (
                    <span className="mt-0.5 flex items-center gap-1.5 text-xs text-slate-500">
                      <StatusChip tone="neutral">User-supplied source</StatusChip>
                      {savedEvent.source_url ? (
                        <a
                          href={savedEvent.source_url}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 font-medium text-teal-700 underline hover:text-teal-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600"
                        >
                          {savedEvent.source_title ?? "Source"}
                          <ExternalLink size={12} aria-hidden />
                        </a>
                      ) : (
                        <span>{savedEvent.source_title ?? "Source"}</span>
                      )}
                    </span>
                  )}
                </span>
                <span className="flex shrink-0 items-center gap-1">
                  <a
                    href={icsUrlForEvent(savedEvent)}
                    download="rds-career-atlas-event.ics"
                    className="inline-flex min-h-11 items-center rounded-lg border border-slate-300 bg-card px-3 text-sm font-semibold text-ink transition-colors duration-150 hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600"
                  >
                    .ics
                  </a>
                  {confirmEventId === savedEvent.id ? (
                    <span className="flex items-center gap-2">
                      <button
                        type="button"
                        aria-label={`Confirm remove event ${savedEvent.title}`}
                        className="min-h-11 rounded-lg bg-red-600 px-3 text-sm font-semibold text-white transition-colors duration-150 hover:bg-red-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-600"
                        onClick={() => void onRemoveEvent(savedEvent.id)}
                      >
                        Confirm remove
                      </button>
                      <button
                        type="button"
                        aria-label={`Keep event ${savedEvent.title}`}
                        className="min-h-11 rounded-lg border border-slate-300 bg-card px-3 text-sm font-semibold text-ink transition-colors duration-150 hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600"
                        onClick={() => setConfirmEventId(null)}
                      >
                        Keep
                      </button>
                    </span>
                  ) : (
                    <button
                      type="button"
                      aria-label={`Remove event ${savedEvent.title}`}
                      className="flex min-h-11 min-w-11 items-center justify-center rounded-lg text-red-700 transition-colors duration-150 hover:bg-red-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-600"
                      onClick={() => setConfirmEventId(savedEvent.id)}
                    >
                      <Trash2 size={16} aria-hidden />
                    </button>
                  )}
                </span>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </SectionShell>
  );
}
