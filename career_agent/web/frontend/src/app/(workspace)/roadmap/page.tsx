"use client";

import { useEffect, useState } from "react";

import { BookOpen, Check, ExternalLink, ListChecks, Plus, Trash2, Undo2 } from "lucide-react";

import SectionShell from "@/components/SectionShell";

import Button from "@/components/ui/Button";

import Card from "@/components/ui/Card";

import Field, { CONTROL_CLASSES } from "@/components/ui/Field";

import StatusChip from "@/components/ui/StatusChip";

import {
  addRoadmapItem,
  addSource,
  deleteRoadmapItem,
  deleteSource,
  listRoadmap,
  listSources,
  setRoadmapDone,
} from "@/lib/api";

import type { RoadmapItem, SourceKind, SourceRecord } from "@/lib/api";

const SOURCE_KINDS: { value: SourceKind; label: string }[] = [
  { value: "course", label: "Course" },
  { value: "video", label: "Video / playlist" },
  { value: "practice", label: "Practice" },
  { value: "job", label: "Job posting" },
  { value: "event", label: "Event" },
  { value: "other", label: "Other" },
];

function isValidHttpsUrl(value: string): boolean {
  try {
    const parsed = new URL(value);
    return parsed.protocol === "https:" && Boolean(parsed.hostname);
  } catch {
    return false;
  }
}

import { formatWhen } from "@/lib/activity";

function formatTimestamp(iso: string): string {
  // Same short UTC rendering as the activity feed; a locale string is long
  // enough to overflow the completed-actions list on narrow screens.
  return formatWhen(iso);
}

function Provenance({ item }: { item: RoadmapItem }) {
  if (!item.source_id) {
    return <p className="mt-1 text-xs text-slate-500">Source no longer saved.</p>;
  }
  return (
    <p className="mt-1 text-xs text-slate-500">
      <StatusChip tone="neutral" className="mr-1.5">User-supplied source</StatusChip>
      {item.source_url ? (
        <a
          href={item.source_url}
          target="_blank"
          rel="noreferrer"
          className="inline-flex items-center gap-1 font-medium text-teal-700 underline hover:text-teal-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600"
        >
          {item.source_title ?? "Untitled source"}
          <ExternalLink size={12} aria-hidden />
        </a>
      ) : (
        <span>{item.source_title ?? "Untitled source"}</span>
      )}
    </p>
  );
}

export default function RoadmapPage() {
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [sources, setSources] = useState<SourceRecord[]>([]);
  const [items, setItems] = useState<RoadmapItem[]>([]);

  const [sourceTitle, setSourceTitle] = useState("");
  const [sourceUrl, setSourceUrl] = useState("");
  const [sourceKind, setSourceKind] = useState<SourceKind>("course");
  const [sourceNote, setSourceNote] = useState("");
  const [sourceErrors, setSourceErrors] = useState<{ title?: string; url?: string }>({});
  const [sourceBusy, setSourceBusy] = useState(false);
  const [sourceSaved, setSourceSaved] = useState(false);
  const [sourceError, setSourceError] = useState<string | null>(null);
  const [confirmSourceId, setConfirmSourceId] = useState<number | null>(null);

  const [actionTitle, setActionTitle] = useState("");
  const [actionSourceId, setActionSourceId] = useState<number | "">("");
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionBusy, setActionBusy] = useState(false);
  const [actionSaved, setActionSaved] = useState(false);

  const [toggleBusyId, setToggleBusyId] = useState<number | null>(null);
  const [itemError, setItemError] = useState<string | null>(null);
  const [confirmItemId, setConfirmItemId] = useState<number | null>(null);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        const [savedSources, savedItems] = await Promise.all([listSources(), listRoadmap()]);
        if (cancelled) return;
        setSources(savedSources);
        setItems(savedItems);
        setActionSourceId((current) => current || savedSources[0]?.id || "");
      } catch (err) {
        if (!cancelled) setLoadError(err instanceof Error ? err.message : "Could not load your roadmap.");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    load();
    return () => {
      cancelled = true;
    };
  }, []);

  async function onAddSource(event: React.FormEvent) {
    event.preventDefault();
    const errors: { title?: string; url?: string } = {};
    if (!sourceTitle.trim()) errors.title = "Give the source a title.";
    if (!isValidHttpsUrl(sourceUrl.trim())) errors.url = "Enter a full HTTPS URL, e.g. https://example.com/page.";
    setSourceErrors(errors);
    if (Object.keys(errors).length > 0) return;
    setSourceError(null);
    setSourceSaved(false);
    setSourceBusy(true);
    try {
      await addSource({
        kind: sourceKind,
        title: sourceTitle.trim(),
        url: sourceUrl.trim(),
        note: sourceNote.trim(),
      });
      const saved = await listSources();
      setSources(saved);
      setActionSourceId((current) => current || saved[0]?.id || "");
      setSourceTitle("");
      setSourceUrl("");
      setSourceNote("");
      setSourceSaved(true);
    } catch (err) {
      setSourceError(err instanceof Error ? err.message : "Could not save the source.");
    } finally {
      setSourceBusy(false);
    }
  }

  async function onRemoveSource(id: number) {
    setSourceError(null);
    try {
      await deleteSource(id);
      const saved = await listSources();
      setSources(saved);
      setActionSourceId((current) => (current === id ? saved[0]?.id || "" : current));
      setConfirmSourceId(null);
    } catch (err) {
      setSourceError(err instanceof Error ? err.message : "Could not remove the source.");
      setConfirmSourceId(null);
    }
  }

  async function onAddAction(event: React.FormEvent) {
    event.preventDefault();
    if (!actionSourceId) {
      setActionError("Save a source first, then attach an action to it.");
      return;
    }
    if (!actionTitle.trim()) {
      setActionError("Give the action a title.");
      return;
    }
    setActionError(null);
    setActionSaved(false);
    setActionBusy(true);
    try {
      await addRoadmapItem({ title: actionTitle.trim(), source_id: actionSourceId });
      setItems(await listRoadmap());
      setActionTitle("");
      setActionSaved(true);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Could not add the action.");
    } finally {
      setActionBusy(false);
    }
  }

  async function onToggle(item: RoadmapItem) {
    setItemError(null);
    setToggleBusyId(item.id);
    try {
      await setRoadmapDone(item.id, !item.done);
      setItems(await listRoadmap());
    } catch (err) {
      setItemError(err instanceof Error ? err.message : "Could not update the action.");
    } finally {
      setToggleBusyId(null);
    }
  }

  async function onRemoveItem(id: number) {
    setItemError(null);
    try {
      await deleteRoadmapItem(id);
      setItems(await listRoadmap());
      setConfirmItemId(null);
    } catch (err) {
      setItemError(err instanceof Error ? err.message : "Could not remove the action.");
      setConfirmItemId(null);
    }
  }

  if (loading) {
    return (
      <SectionShell title="Roadmap" description="Loading your saved sources and actions…">
        <p role="status" className="text-sm text-slate-500">Loading your roadmap…</p>
      </SectionShell>
    );
  }

  const doneCount = items.filter((item) => item.done).length;
  const openItems = items.filter((item) => !item.done);
  const doneItems = items.filter((item) => item.done);

  return (
    <SectionShell
      title="Roadmap"
      description="A small checklist you build from sources you save yourself. Every action names its source; completion is checklist progress only, not a score."
    >
      <div className="flex min-w-0 flex-col gap-6">
        {loadError && (
          <Card>
            <p role="alert" className="text-sm text-red-600">{loadError}</p>
          </Card>
        )}

        <Card aria-label="Add a user-supplied source">
          <div className="flex items-center gap-2">
            <BookOpen size={18} aria-hidden className="text-teal-700" />
            <h2 className="text-base font-semibold text-ink">Add a source</h2>
            <StatusChip tone="neutral">User-supplied source</StatusChip>
          </div>
          <p className="mt-2 text-sm text-slate-500">
            Save a link you found yourself — a course, video, practice page, or posting. Sources you enter are
            labelled &quot;User-supplied source&quot;; RDS Career Atlas does not web-verify them.
          </p>
          <form onSubmit={onAddSource} className="mt-4 flex flex-col gap-4">
            <Field label="Title" error={sourceErrors.title ?? null}>
              <input
                aria-label="Source title"
                className={CONTROL_CLASSES}
                value={sourceTitle}
                placeholder="e.g. NPTEL Data Structures course"
                onChange={(e) => setSourceTitle(e.target.value)}
              />
            </Field>
            <Field label="URL" hint="Must be a full HTTPS address." error={sourceErrors.url ?? null}>
              <input
                aria-label="Source URL"
                className={CONTROL_CLASSES}
                value={sourceUrl}
                placeholder="https://…"
                inputMode="url"
                onChange={(e) => setSourceUrl(e.target.value)}
              />
            </Field>
            <Field label="Source kind">
              <select
                aria-label="Source kind"
                className={CONTROL_CLASSES}
                value={sourceKind}
                onChange={(e) => setSourceKind(e.target.value as SourceKind)}
              >
                {SOURCE_KINDS.map((kind) => (
                  <option key={kind.value} value={kind.value}>
                    {kind.label}
                  </option>
                ))}
              </select>
            </Field>
            <Field label="Note (optional)">
              <input
                aria-label="Source note"
                className={CONTROL_CLASSES}
                value={sourceNote}
                placeholder="Why this source matters to your goal"
                onChange={(e) => setSourceNote(e.target.value)}
              />
            </Field>
            <div className="flex items-center gap-3">
              <Button type="submit" disabled={sourceBusy}>
                {sourceBusy ? "Saving…" : "Save source"}
              </Button>
              {sourceSaved && <StatusChip tone="positive">Source saved</StatusChip>}
            </div>
            {sourceError && <p role="alert" className="text-sm text-red-600">{sourceError}</p>}
          </form>
        </Card>

        <Card aria-label="Saved sources">
          <h2 className="text-base font-semibold text-ink">Saved sources</h2>
          {sources.length === 0 ? (
            <p className="mt-2 text-sm text-slate-500">
              No sources yet. Use the form above to save your first one — nothing is pre-filled or invented.
            </p>
          ) : (
            <ul className="mt-3 flex flex-col gap-2" aria-label="Saved sources list">
              {sources.map((source) => (
                <li
                  key={source.id}
                  className="flex min-h-11 items-center justify-between gap-2 rounded-lg border border-slate-200 bg-paper px-3 py-2"
                >
                  <span className="min-w-0">
                    <span className="block truncate text-sm font-medium text-ink">{source.title}</span>
                    <span className="mt-0.5 flex flex-wrap items-center gap-1.5 text-xs text-slate-500">
                      <StatusChip tone="neutral">User-supplied source</StatusChip>
                      <StatusChip tone="neutral">{source.kind}</StatusChip>
                      <a
                        href={source.url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 font-medium text-teal-700 underline hover:text-teal-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600"
                      >
                        Open link
                        <ExternalLink size={12} aria-hidden />
                      </a>
                    </span>
                    {source.note && <span className="mt-0.5 block text-xs text-slate-500">{source.note}</span>}
                  </span>
                  {confirmSourceId === source.id ? (
                    <span className="flex shrink-0 items-center gap-2">
                      <button
                        type="button"
                        aria-label={`Confirm remove source ${source.title}`}
                        className="min-h-11 rounded-lg bg-red-600 px-3 text-sm font-semibold text-white transition-colors duration-150 hover:bg-red-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-600"
                        onClick={() => void onRemoveSource(source.id)}
                      >
                        Confirm remove
                      </button>
                      <button
                        type="button"
                        aria-label={`Keep source ${source.title}`}
                        className="min-h-11 rounded-lg border border-slate-300 bg-card px-3 text-sm font-semibold text-ink transition-colors duration-150 hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600"
                        onClick={() => setConfirmSourceId(null)}
                      >
                        Keep
                      </button>
                    </span>
                  ) : (
                    <button
                      type="button"
                      aria-label={`Remove source ${source.title}`}
                      className="flex min-h-11 min-w-11 shrink-0 items-center justify-center rounded-lg text-red-700 transition-colors duration-150 hover:bg-red-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-600"
                      onClick={() => setConfirmSourceId(source.id)}
                    >
                      <Trash2 size={16} aria-hidden />
                    </button>
                  )}
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      <div className="flex min-w-0 flex-col gap-6">
        <Card aria-label="Add a roadmap action">
          <div className="flex items-center gap-2">
            <Plus size={18} aria-hidden className="text-teal-700" />
            <h2 className="text-base font-semibold text-ink">Add an action</h2>
          </div>
          {sources.length === 0 ? (
            <p className="mt-2 text-sm text-slate-500">
              Save a source first — every roadmap action is grounded in one of your own saved sources.
            </p>
          ) : (
            <form onSubmit={onAddAction} className="mt-4 flex flex-col gap-4">
              <Field label="Source" hint="The action must point at one of your saved sources.">
                <select
                  aria-label="Action source"
                  className={CONTROL_CLASSES}
                  value={actionSourceId}
                  onChange={(e) => setActionSourceId(Number(e.target.value))}
                >
                  {sources.map((source) => (
                    <option key={source.id} value={source.id}>
                      {source.title} ({source.kind})
                    </option>
                  ))}
                </select>
              </Field>
              <Field label="Action title">
                <input
                  aria-label="Action title"
                  className={CONTROL_CLASSES}
                  value={actionTitle}
                  placeholder="e.g. Finish the first problem set"
                  onChange={(e) => setActionTitle(e.target.value)}
                />
              </Field>
              <div className="flex items-center gap-3">
                <Button type="submit" disabled={actionBusy || !actionTitle.trim()}>
                  {actionBusy ? "Adding…" : "Add action"}
                </Button>
                {actionSaved && <StatusChip tone="positive">Action added</StatusChip>}
              </div>
              {actionError && <p role="alert" className="text-sm text-red-600">{actionError}</p>}
            </form>
          )}
        </Card>

        <Card aria-label="Roadmap checklist">
          <div className="flex items-center gap-2">
            <ListChecks size={18} aria-hidden className="text-teal-700" />
            <h2 className="text-base font-semibold text-ink">Your checklist</h2>
          </div>
          <p className="mt-2 text-sm font-medium text-ink" aria-live="polite">
            {doneCount} of {items.length} actions completed
          </p>
          <p className="mt-1 text-xs text-slate-500">
            Checklist progress only — not a readiness score, hiring likelihood, or measure of real skill.
          </p>
          {itemError && (
            <p role="alert" className="mt-3 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
              {itemError}
            </p>
          )}
          {items.length === 0 ? (
            <div className="mt-4 rounded-lg border border-dashed border-slate-300 bg-paper p-4">
              <p className="text-sm font-medium text-ink">No actions yet</p>
              <p className="mt-1 text-sm text-slate-500">
                {sources.length === 0
                  ? "Save your first source on the left, then turn it into an action here. No example actions are shown — yours will be the only ones listed."
                  : "Pick one of your saved sources above and give it an action title."}
              </p>
            </div>
          ) : (
            <div className="mt-3 flex flex-col gap-4">
              {openItems.length > 0 && (
                <ul className="flex flex-col gap-2" aria-label="Open actions">
                  {openItems.map((item) => (
                    <li
                      key={item.id}
                      className="flex min-h-11 items-start justify-between gap-2 rounded-lg border border-slate-200 bg-paper px-3 py-2"
                    >
                      <span className="min-w-0 pt-1">
                        <span className="block text-sm font-medium text-ink">{item.title}</span>
                        <Provenance item={item} />
                      </span>
                      <span className="flex shrink-0 items-center gap-1">
                        <button
                          type="button"
                          aria-label={`Mark "${item.title}" as completed`}
                          disabled={toggleBusyId === item.id}
                          className="flex min-h-11 min-w-11 items-center justify-center rounded-lg text-teal-700 transition-colors duration-150 hover:bg-teal-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600 disabled:opacity-50"
                          onClick={() => void onToggle(item)}
                        >
                          <Check size={18} aria-hidden />
                        </button>
                        <button
                          type="button"
                          aria-label={`Remove action ${item.title}`}
                          className="flex min-h-11 min-w-11 items-center justify-center rounded-lg text-red-700 transition-colors duration-150 hover:bg-red-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-600"
                          onClick={() => setConfirmItemId(item.id)}
                        >
                          <Trash2 size={16} aria-hidden />
                        </button>
                      </span>
                      {confirmItemId === item.id && (
                        <span className="flex shrink-0 flex-wrap items-center gap-2">
                          <button
                            type="button"
                            aria-label={`Confirm remove action ${item.title}`}
                            className="min-h-11 rounded-lg bg-red-600 px-3 text-sm font-semibold text-white transition-colors duration-150 hover:bg-red-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-600"
                            onClick={() => void onRemoveItem(item.id)}
                          >
                            Confirm remove
                          </button>
                          <button
                            type="button"
                            aria-label={`Keep action ${item.title}`}
                            className="min-h-11 rounded-lg border border-slate-300 bg-card px-3 text-sm font-semibold text-ink transition-colors duration-150 hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600"
                            onClick={() => setConfirmItemId(null)}
                          >
                            Keep
                          </button>
                        </span>
                      )}
                    </li>
                  ))}
                </ul>
              )}
              {doneItems.length > 0 && (
                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">Completed</h3>
                  <ul className="mt-2 flex flex-col gap-2" aria-label="Completed actions">
                    {doneItems.map((item) => (
                      <li
                        key={item.id}
                        className="flex min-h-11 items-start justify-between gap-2 rounded-lg border border-emerald-600/30 bg-emerald-50/50 px-3 py-2"
                      >
                        <span className="min-w-0 pt-1">
                          <span className="block text-sm font-medium text-ink line-through decoration-slate-400">
                            {item.title}
                          </span>
                          <Provenance item={item} />
                          {item.completed_at && (
                            <p className="mt-0.5 text-xs text-slate-500">
                              Completed {formatTimestamp(item.completed_at)}
                            </p>
                          )}
                        </span>
                        <button
                          type="button"
                          aria-label={`Undo completion of "${item.title}"`}
                          disabled={toggleBusyId === item.id}
                          className="flex min-h-11 min-w-11 shrink-0 items-center justify-center rounded-lg text-slate-600 transition-colors duration-150 hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600 disabled:opacity-50"
                          onClick={() => void onToggle(item)}
                        >
                          <Undo2 size={16} aria-hidden />
                        </button>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}
        </Card>
      </div>
    </SectionShell>
  );
}
