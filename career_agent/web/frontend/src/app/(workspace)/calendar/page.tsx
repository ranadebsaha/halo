"use client";

import { useEffect, useRef, useState } from "react";

import Link from "next/link";

import { CalendarDays, ChevronLeft, ChevronRight, ExternalLink, ListChecks, Plus, Trash2, X } from "lucide-react";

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
  getCalendarWorkspace,
  icsDownloadUrl,
  icsUrlForEvent,
  listEvents,
  listSources,
} from "@/lib/api";

import type { CalendarResponse } from "@/lib/types";

import {
  CALENDAR_VIEWS,
  WEEKDAY_LABELS,
  dayFromTimestamp,
  timeFromTimestamp,
  type CalendarView,
  type CalendarWorkspace,
} from "@/lib/calendarWorkspace";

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

  // Task 23: the workspace views are a separate, authenticated read. A failure
  // here is reported in its own card and never blocks the event editor.
  const [workspace, setWorkspace] = useState<CalendarWorkspace | null>(null);
  const [workspaceLoading, setWorkspaceLoading] = useState(true);
  const [workspaceError, setWorkspaceError] = useState<string | null>(null);
  const [view, setView] = useState<CalendarView>("month");
  const [month, setMonth] = useState<string | undefined>(undefined);
  const [addOpen, setAddOpen] = useState(false);
  const addButtonRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!addOpen) return;
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setAddOpen(false);
        addButtonRef.current?.focus();
      }
    }
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [addOpen]);

  function closeAdd() {
    setAddOpen(false);
    addButtonRef.current?.focus();
  }

  async function loadWorkspace(monthValue: string | undefined) {
    try {
      const next = await getCalendarWorkspace(monthValue);
      setWorkspace(next);
      setWorkspaceError(null);
    } catch (err) {
      setWorkspaceError(err instanceof Error ? err.message : "Could not load your calendar workspace.");
    } finally {
      setWorkspaceLoading(false);
    }
  }

  useEffect(() => {
    void loadWorkspace(month);
  }, [month]);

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
      await loadWorkspace(month);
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
      await loadWorkspace(month);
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
    <>
    <SectionShell
      title="Calendar"
      description="Your calendar, from the events you saved. Use Add event to build a payload, download it as .ics, and save it here."
    >
      <Card aria-label="Calendar workspace" className="flex flex-col gap-4 lg:col-span-2">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <CalendarDays size={18} aria-hidden className="text-teal-700" />
            <h2 className="text-base font-semibold text-ink">Calendar workspace</h2>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <div role="group" aria-label="Calendar view" className="flex flex-wrap items-center gap-2">
              {CALENDAR_VIEWS.map((option) => (
                <button
                  key={option.value}
                  type="button"
                  aria-pressed={view === option.value}
                  onClick={() => setView(option.value)}
                  className={`min-h-11 rounded-lg border px-3 text-sm font-semibold transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600 ${
                    view === option.value
                      ? "border-teal-600 bg-teal-600 text-white"
                      : "border-slate-300 bg-card text-ink hover:bg-slate-50"
                  }`}
                >
                  {option.label}
                </button>
              ))}
            </div>
            <button
              ref={addButtonRef}
              type="button"
              onClick={() => setAddOpen(true)}
              className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg bg-teal-600 px-4 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-teal-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600 focus-visible:ring-offset-2"
            >
              <Plus size={16} aria-hidden />
              Add event
            </button>
          </div>
        </div>

        {workspaceLoading ? (
          <p className="text-sm text-slate-500">Loading your calendar…</p>
        ) : workspaceError ? (
          <p role="alert" className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
            {workspaceError}
          </p>
        ) : !workspace ? null : (
          <>
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                aria-label="Previous month"
                onClick={() => setMonth(workspace.month.previous)}
                className="flex min-h-11 min-w-11 items-center justify-center rounded-lg border border-slate-300 bg-card text-ink transition-colors duration-150 hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600"
              >
                <ChevronLeft size={16} aria-hidden />
              </button>
              <p aria-label="Displayed month" className="min-w-36 text-sm font-semibold text-ink">
                {workspace.month.label}
              </p>
              <button
                type="button"
                aria-label="Next month"
                onClick={() => setMonth(workspace.month.next)}
                className="flex min-h-11 min-w-11 items-center justify-center rounded-lg border border-slate-300 bg-card text-ink transition-colors duration-150 hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600"
              >
                <ChevronRight size={16} aria-hidden />
              </button>
              <select
                aria-label="Jump to a recorded month"
                className="min-h-11 rounded-lg border border-slate-300 bg-card px-2 text-sm text-ink focus:border-teal-600 focus:outline-none focus-visible:ring-2 focus-visible:ring-teal-600/30"
                value={workspace.month.value}
                onChange={(event) => setMonth(event.target.value)}
              >
                {workspace.months.map((value) => (
                  <option key={value} value={value}>
                    {value}
                  </option>
                ))}
              </select>
              <StatusChip tone="neutral">{workspace.counts.events_in_month} in this month</StatusChip>
              <StatusChip tone="neutral">{workspace.counts.upcoming} upcoming</StatusChip>
            </div>

            {view === "month" && (
              <div className="overflow-x-auto">
                <table
                  aria-label={`${workspace.month.label} calendar`}
                  className="w-full min-w-[560px] table-fixed border-collapse text-left"
                >
                  <thead>
                    <tr>
                      {WEEKDAY_LABELS.map((label) => (
                        <th
                          key={label}
                          scope="col"
                          className="border border-slate-200 bg-paper px-2 py-1 text-xs font-semibold text-slate-500"
                        >
                          {label}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {Array.from({ length: 6 }, (_, week) => (
                      <tr key={`week-${week}`}>
                        {workspace.month.grid.slice(week * 7, week * 7 + 7).map((cell) => {
                          const dayEvents = workspace.events_in_month.filter((entry) => entry.day === cell.date);
                          return (
                            <td
                              key={cell.date}
                              className={`h-16 border border-slate-200 px-2 py-2 align-top ${
                                cell.in_month ? "bg-card" : "bg-slate-50 text-slate-400"
                              }`}
                            >
                              <span className="block text-xs font-semibold">{cell.day}</span>
                              <ul className="mt-1 flex flex-col gap-0.5">
                                {dayEvents.map((entry) => (
                                  <li key={entry.id} className="truncate text-[11px] text-ink" title={entry.title}>
                                    {entry.title}
                                  </li>
                                ))}
                              </ul>
                            </td>
                          );
                        })}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {view === "agenda" &&
              (workspace.agenda.length === 0 ? (
                <p className="text-sm text-slate-500">
                  Nothing upcoming. Save an event and it appears here in date order.
                </p>
              ) : (
                <ul className="flex flex-col gap-2" aria-label="Agenda events">
                  {workspace.agenda.map((entry) => (
                    <li
                      key={`${entry.id}-${entry.start}`}
                      className="flex min-h-11 flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-paper px-3 py-2"
                    >
                      <span className="min-w-0">
                        <span className="block truncate text-sm font-medium text-ink">{entry.title}</span>
                        <span className="mt-0.5 block text-xs text-slate-500">
                          {dayFromTimestamp(entry.start)}
                          {timeFromTimestamp(entry.start) ? ` · ${timeFromTimestamp(entry.start)}` : ""}
                          {entry.location ? ` · ${entry.location}` : ""}
                        </span>
                      </span>
                      {entry.source_url && entry.source_title && (
                        <a
                          href={entry.source_url}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex min-h-11 items-center gap-1 text-sm font-medium text-teal-700 underline hover:text-teal-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600"
                        >
                          {entry.source_title}
                          <ExternalLink size={12} aria-hidden />
                        </a>
                      )}
                    </li>
                  ))}
                </ul>
              ))}

            {view === "history" &&
              (workspace.history.length === 0 ? (
                <p className="text-sm text-slate-500">
                  No recorded history yet. Completed actions, held events, and finished diagnostics appear
                  here.
                </p>
              ) : (
                <ul className="flex flex-col gap-2" aria-label="Completion history">
                  {workspace.history.map((entry) => (
                    <li key={entry.id} className="rounded-lg border border-slate-200 bg-paper px-3 py-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <StatusChip tone="neutral">
                          {entry.kind === "event"
                            ? "Event held"
                            : entry.kind === "roadmap_completion"
                              ? "Roadmap"
                              : entry.kind === "action_completion"
                                ? "Tracked action"
                                : "Diagnostic"}
                        </StatusChip>
                        <span className="text-xs text-slate-500">{dayFromTimestamp(entry.occurred_at)}</span>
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
              ))}

            {view === "month" && workspace.unscheduled.length > 0 && (
              <div className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2">
                <p className="text-xs font-semibold text-amber-900">Not placed on a day</p>
                <ul className="mt-1 flex flex-col gap-1" aria-label="Events without a readable date">
                  {workspace.unscheduled.map((entry) => (
                    <li key={entry.id} className="text-xs text-amber-900">
                      {entry.title} — {entry.note}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            <div className="flex flex-col gap-1 text-xs text-slate-500">
              <p>{workspace.notes.dates}</p>
              <p>
                {workspace.notes.clock} {workspace.notes.sync}
              </p>
            </div>
          </>
        )}
      </Card>

      <Card aria-label="Learning plans" className="flex flex-col gap-3 lg:col-span-2">
        <div className="flex items-center gap-2">
          <ListChecks size={18} aria-hidden className="text-teal-700" />
          <h2 className="text-base font-semibold text-ink">Learning plans</h2>
        </div>
        {workspaceLoading ? (
          <p className="text-sm text-slate-500">Loading your plans…</p>
        ) : !workspace || workspace.learning_plans.length === 0 ? (
          <p className="text-sm text-slate-500">
            No open plans. Roadmap actions and tracked learning you have not finished appear here.
          </p>
        ) : (
          <ul className="flex flex-col gap-2" aria-label="Learning plans list">
            {workspace.learning_plans.map((plan) => (
              <li
                key={`${plan.kind}-${plan.id}`}
                className="flex min-h-11 flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-paper px-3 py-2"
              >
                <span className="min-w-0">
                  <span className="block truncate text-sm font-medium text-ink">{plan.title}</span>
                  <span className="mt-0.5 block text-xs text-slate-500">
                    {plan.state_label} · {plan.note}
                  </span>
                </span>
                <span className="flex shrink-0 items-center gap-2">
                  {plan.source_url && plan.source_title && (
                    <a
                      href={plan.source_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex min-h-11 items-center gap-1 text-sm font-medium text-teal-700 underline hover:text-teal-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600"
                    >
                      {plan.source_title}
                      <ExternalLink size={12} aria-hidden />
                    </a>
                  )}
                  <Link
                    href={plan.href}
                    className="inline-flex min-h-11 items-center text-sm font-medium text-teal-700 underline hover:text-teal-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600"
                  >
                    Open
                  </Link>
                </span>
              </li>
            ))}
          </ul>
        )}
      </Card>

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
            No events saved yet. Use Add event to build a payload and save it to keep it here.
          </p>
        ) : (
          <ul className="mt-3 flex flex-col gap-2" aria-label="Saved events list">
            {events.map((savedEvent) => (
              <li
                key={savedEvent.id}
                className="flex min-h-11 flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-paper px-3 py-2"
              >
                <span className="min-w-0 flex-1 basis-48">
                  <span className="block truncate text-sm font-medium text-ink" title={savedEvent.title}>{savedEvent.title}</span>
                  <span className="mt-0.5 block break-words text-xs text-slate-500">
                    {dayFromTimestamp(savedEvent.start)}{timeFromTimestamp(savedEvent.start) ? ` ${timeFromTimestamp(savedEvent.start)}` : ""} → {dayFromTimestamp(savedEvent.end)}{timeFromTimestamp(savedEvent.end) ? ` ${timeFromTimestamp(savedEvent.end)}` : ""}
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

    {addOpen && (
      <div className="fixed inset-0 z-50 flex items-end justify-center p-0 sm:items-center sm:p-4">
        <div aria-hidden onClick={closeAdd} className="absolute inset-0 bg-ink/40" />
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Add event"
          className="relative flex max-h-[92vh] w-full max-w-2xl flex-col gap-4 overflow-y-auto rounded-t-2xl bg-card p-4 shadow-card sm:rounded-2xl sm:p-6"
        >
          <div className="flex items-start justify-between gap-3">
            <div>
              <h2 className="text-lg font-semibold text-ink">Add event</h2>
              <p className="mt-1 text-sm text-slate-500">
                Build a strict JSON payload, download it as .ics, and save it to your calendar.
              </p>
            </div>
            <button
              type="button"
              aria-label="Close"
              onClick={closeAdd}
              className="flex min-h-11 min-w-11 shrink-0 items-center justify-center rounded-lg text-ink transition-colors hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600"
            >
              <X size={18} aria-hidden />
            </button>
          </div>

          <form onSubmit={onSubmit} className="flex flex-col gap-4">
            <Field label="Title">
              <input aria-label="Title" className={CONTROL_CLASSES} value={event.title} onChange={(e) => updateField("title", e.target.value)} />
            </Field>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Start">
                <input aria-label="Start" type="datetime-local" className={CONTROL_CLASSES} value={event.start} onChange={(e) => updateField("start", e.target.value)} />
              </Field>
              <Field label="End">
                <input aria-label="End" type="datetime-local" className={CONTROL_CLASSES} value={event.end} onChange={(e) => updateField("end", e.target.value)} />
              </Field>
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Location">
                <input aria-label="Location" className={CONTROL_CLASSES} value={event.location} onChange={(e) => updateField("location", e.target.value)} />
              </Field>
              <Field label="Reminder (minutes before)">
                <input aria-label="Reminder (minutes before)" type="number" min={0} className={CONTROL_CLASSES} value={event.reminder_minutes} onChange={(e) => updateField("reminder_minutes", e.target.value)} />
              </Field>
            </div>
            <Field label="URL">
              <input aria-label="URL" className={CONTROL_CLASSES} value={event.url} onChange={(e) => updateField("url", e.target.value)} />
            </Field>
            <Field label="Notes">
              <textarea aria-label="Notes" className={CONTROL_CLASSES} rows={3} value={event.notes} onChange={(e) => updateField("notes", e.target.value)} />
            </Field>
            <SourceContextPanel value={sourceContext} onChange={setSourceContext} />
            <Button type="submit" disabled={busy || !event.title.trim() || !event.start || !event.end || !sourceContext.trim()}>
              {busy ? "Building…" : "Build calendar payload"}
            </Button>
            {error && <p role="alert" className="text-sm text-red-600">{error}</p>}
          </form>

          <div aria-label="Calendar payload" className="flex flex-col gap-4 border-t border-slate-200 pt-4">
            <h3 className="text-sm font-semibold text-ink">Calendar payload</h3>
            {!result && <p className="text-sm text-slate-500">The JSON payload appears here after you build it.</p>}
            {result && (
              <>
                <pre className="overflow-x-auto rounded-lg bg-slate-50 p-4 font-mono text-xs text-ink">{JSON.stringify(result.event, null, 2)}</pre>
                <a
                  href={icsDownloadUrl(result.ics_url)}
                  download="rds-career-atlas-event.ics"
                  className="inline-flex min-h-11 items-center justify-center self-start rounded-lg bg-emerald-600 px-4 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-emerald-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600"
                >
                  Download .ics
                </a>
                <div className="flex flex-col gap-3 border-t border-slate-200 pt-4">
                  <Field label="Link to a saved source (optional)" hint="Grounds the event in one of your user-supplied sources.">
                    <select aria-label="Event source" className={CONTROL_CLASSES} value={eventSourceId} onChange={(e) => setEventSourceId(e.target.value === "" ? "" : Number(e.target.value))}>
                      <option value="">No source</option>
                      {sources.map((source) => (
                        <option key={source.id} value={source.id}>
                          {source.title} ({source.kind})
                        </option>
                      ))}
                    </select>
                  </Field>
                  <div className="flex flex-wrap items-center gap-3">
                    <Button type="button" variant="secondary" onClick={() => void onSaveEvent()} disabled={saveBusy}>
                      {saveBusy ? "Saving…" : "Save event to workspace"}
                    </Button>
                    {saved && <StatusChip tone="positive">Event saved</StatusChip>}
                  </div>
                  {saveError && <p role="alert" className="text-sm text-red-600">{saveError}</p>}
                </div>
              </>
            )}
          </div>
        </div>
      </div>
    )}
    </>
  );
}
