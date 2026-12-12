"use client";

import { useEffect, useState } from "react";

import { BookOpenCheck, ExternalLink, Filter, ListChecks } from "lucide-react";

import SectionShell from "@/components/SectionShell";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import Field, { CONTROL_CLASSES } from "@/components/ui/Field";
import StatusChip from "@/components/ui/StatusChip";

import {
  clearActionEngagement,
  listDevelopmentActions,
  listEngagedActions,
  saveActionEngagement,
} from "@/lib/api";
import {
  DIFFICULTY_LABELS,
  MODE_LABELS,
  formatDuration,
  type DevelopmentActionCatalog,
  type DevelopmentActionItem,
  type EngagedAction,
} from "@/lib/developmentActions";

const DURATION_OPTIONS: { value: string; label: string }[] = [
  { value: "30", label: "30 min or less" },
  { value: "60", label: "1 hour or less" },
  { value: "240", label: "4 hours or less" },
  { value: "1200", label: "20 hours or less" },
];

export default function RecommendedActionsPage() {
  const [catalog, setCatalog] = useState<DevelopmentActionCatalog | null>(null);
  const [engaged, setEngaged] = useState<EngagedAction[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [actionType, setActionType] = useState("");
  const [difficulty, setDifficulty] = useState("");
  const [language, setLanguage] = useState("");
  const [mode, setMode] = useState("");
  const [maxDuration, setMaxDuration] = useState("");

  const [busyId, setBusyId] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  // One place builds the query so a reload after an engagement change asks for
  // exactly the filters the user currently sees.
  function currentQuery() {
    return {
      action_type: actionType || undefined,
      difficulty: (difficulty || undefined) as
        | DevelopmentActionCatalog["applied_filters"]["difficulty"]
        | undefined,
      language: language || undefined,
      mode: (mode || undefined) as DevelopmentActionCatalog["applied_filters"]["mode"] | undefined,
      max_duration_minutes: maxDuration ? Number(maxDuration) : undefined,
    };
  }

  useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        const next = await listDevelopmentActions(currentQuery());
        const saved = await listEngagedActions();
        if (cancelled) return;
        setCatalog(next);
        setEngaged(saved.actions);
        setLoadError(null);
      } catch (err) {
        if (!cancelled) setLoadError(err instanceof Error ? err.message : "Could not load recommended actions.");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    load();
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [actionType, difficulty, language, mode, maxDuration]);

  async function onEngage(item: DevelopmentActionItem, state: string) {
    setActionError(null);
    setBusyId(item.id);
    try {
      const updated = await saveActionEngagement(item.id, { state });
      setCatalog((current) =>
        current
          ? { ...current, actions: current.actions.map((entry) => (entry.id === updated.id ? updated : entry)) }
          : current
      );
      const saved = await listEngagedActions();
      setEngaged(saved.actions);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Could not save that state.");
    } finally {
      setBusyId(null);
    }
  }

  async function onClear(item: DevelopmentActionItem) {
    setActionError(null);
    setBusyId(item.id);
    try {
      await clearActionEngagement(item.id);
      const next = await listDevelopmentActions(currentQuery());
      setCatalog(next);
      const saved = await listEngagedActions();
      setEngaged(saved.actions);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Could not clear that record.");
    } finally {
      setBusyId(null);
    }
  }

  function resetFilters() {
    setActionType("");
    setDifficulty("");
    setLanguage("");
    setMode("");
    setMaxDuration("");
  }

  if (loading) {
    return (
      <SectionShell
        title="Recommended actions"
        description="Loading the reviewed action catalog and your tracked states…"
      >
        <p role="status" className="text-sm text-slate-500">
          Loading recommended actions…
        </p>
      </SectionShell>
    );
  }

  const actions = catalog?.actions ?? [];
  const facets = catalog?.filters;
  const hasFilters = Boolean(actionType || difficulty || language || mode || maxDuration);

  return (
    <SectionShell
      title="Recommended actions"
      description="Grounded learning, practice, assessment, and event actions. Each item names its publisher, its exact link, the outcome it should produce, and the gap it addresses."
    >
      <Card aria-label="Filter recommended actions">
        <div className="flex items-center gap-2">
          <Filter size={18} aria-hidden className="text-teal-700" />
          <h2 className="text-base font-semibold text-ink">Filters</h2>
        </div>
        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          <Field label="Action type">
            <select
              aria-label="Action type"
              className={CONTROL_CLASSES}
              value={actionType}
              onChange={(e) => setActionType(e.target.value)}
            >
              <option value="">Any type</option>
              {(facets?.action_types ?? []).map((facet) => (
                <option key={facet.value} value={facet.value}>
                  {facet.label}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Difficulty">
            <select
              aria-label="Difficulty"
              className={CONTROL_CLASSES}
              value={difficulty}
              onChange={(e) => setDifficulty(e.target.value)}
            >
              <option value="">Any difficulty</option>
              {(facets?.difficulties ?? []).map((value) => (
                <option key={value} value={value}>
                  {DIFFICULTY_LABELS[value]}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Language">
            <select
              aria-label="Language"
              className={CONTROL_CLASSES}
              value={language}
              onChange={(e) => setLanguage(e.target.value)}
            >
              <option value="">Any language</option>
              {(facets?.languages ?? []).map((value) => (
                <option key={value} value={value}>
                  {value}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Mode">
            <select
              aria-label="Mode"
              className={CONTROL_CLASSES}
              value={mode}
              onChange={(e) => setMode(e.target.value)}
            >
              <option value="">Any mode</option>
              {(facets?.modes ?? []).map((value) => (
                <option key={value} value={value}>
                  {MODE_LABELS[value]}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Estimated effort" hint="Durations are estimates stated on each item.">
            <select
              aria-label="Estimated effort"
              className={CONTROL_CLASSES}
              value={maxDuration}
              onChange={(e) => setMaxDuration(e.target.value)}
            >
              <option value="">Any duration</option>
              {DURATION_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </Field>
          <div className="flex items-end">
            <Button type="button" variant="secondary" onClick={resetFilters} disabled={!hasFilters}>
              Clear filters
            </Button>
          </div>
        </div>
        {catalog && (
          <p className="mt-4 text-xs text-slate-500">
            {catalog.summary.filtered_total} of {catalog.summary.catalog_total} actions match.{" "}
            {catalog.summary.note}
          </p>
        )}
      </Card>

      <Card aria-label="Your tracked actions">
        <div className="flex items-center gap-2">
          <ListChecks size={18} aria-hidden className="text-teal-700" />
          <h2 className="text-base font-semibold text-ink">Your tracked actions</h2>
        </div>
        {engaged.length === 0 ? (
          <p className="mt-2 text-sm text-slate-500">
            Nothing tracked yet. Save an action below to keep it here.
          </p>
        ) : (
          <ul className="mt-3 flex flex-col gap-2" aria-label="Tracked actions list">
            {engaged.map((entry) => (
              <li
                key={entry.action_id}
                className="flex min-h-11 flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-paper px-3 py-2"
              >
                <span className="min-w-0">
                  <span className="block truncate text-sm font-medium text-ink">
                    {entry.action?.title ?? entry.action_id}
                  </span>
                  <span className="mt-0.5 block text-xs text-slate-500">
                    {entry.action?.publisher ?? entry.unavailable_reason ?? "Source unavailable"}
                    {entry.note ? ` · ${entry.note}` : ""}
                  </span>
                </span>
                <StatusChip tone={entry.done ? "positive" : "neutral"}>{entry.state_label}</StatusChip>
              </li>
            ))}
          </ul>
        )}
        {catalog && !catalog.discovery.available && (
          <p className="mt-4 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
            {catalog.discovery.reason}
          </p>
        )}
      </Card>

      <div className="lg:col-span-2">
        <Card aria-label="Reviewed action catalog">
          <div className="flex items-center gap-2">
            <BookOpenCheck size={18} aria-hidden className="text-teal-700" />
            <h2 className="text-base font-semibold text-ink">Reviewed action catalog</h2>
          </div>
          {loadError && (
            <p role="alert" className="mt-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
              {loadError}
            </p>
          )}
          {actionError && (
            <p role="alert" className="mt-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
              {actionError}
            </p>
          )}
          {actions.length === 0 ? (
            <p className="mt-3 text-sm text-slate-500">
              No action matches these filters. Clear a filter to see the rest of the catalog.
            </p>
          ) : (
            <ul className="mt-3 flex flex-col gap-3" aria-label="Action catalog list">
              {actions.map((item) => (
                <li key={item.id} className="rounded-lg border border-slate-200 bg-paper p-4">
                  <div className="flex flex-wrap items-center gap-2">
                    <StatusChip tone="neutral">{item.action_type_label}</StatusChip>
                    <StatusChip tone="neutral">{DIFFICULTY_LABELS[item.difficulty]}</StatusChip>
                    <StatusChip tone="neutral">{formatDuration(item.duration_minutes)}</StatusChip>
                    <StatusChip tone="neutral">{MODE_LABELS[item.mode]}</StatusChip>
                    {item.engagement && (
                      <StatusChip tone={item.engagement.done ? "positive" : "warning"}>
                        {item.engagement.state_label}
                      </StatusChip>
                    )}
                  </div>
                  <h3 className="mt-2 text-sm font-semibold text-ink">{item.title}</h3>
                  <p className="mt-1 text-xs text-slate-500">
                    {item.publisher} · {item.source_title} · {item.language}
                  </p>
                  <p className="mt-2 text-sm text-slate-700">{item.expected_outcome}</p>
                  <p className="mt-2 text-xs text-slate-600">
                    <span className="font-semibold text-ink">Why this action: </span>
                    {item.gap_reason}
                  </p>
                  {item.duration_note && <p className="mt-1 text-xs text-slate-500">{item.duration_note}</p>}
                  {item.location_note && <p className="mt-1 text-xs text-slate-500">{item.location_note}</p>}
                  <div className="mt-3 flex flex-wrap items-center gap-2">
                    <a
                      href={item.url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex min-h-11 items-center gap-1 text-sm font-medium text-teal-700 underline hover:text-teal-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600"
                    >
                      Open the source
                      <ExternalLink size={14} aria-hidden />
                    </a>
                    {item.engagement_states.map((state) => {
                      const selected = item.engagement?.state === state.value;
                      return (
                        <button
                          key={state.value}
                          type="button"
                          aria-pressed={selected}
                          aria-label={`${state.label}: ${item.title}`}
                          disabled={busyId === item.id}
                          onClick={() => void onEngage(item, state.value)}
                          className={`min-h-11 rounded-lg border px-3 text-sm font-semibold transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600 disabled:opacity-50 ${
                            selected
                              ? "border-teal-600 bg-teal-600 text-white"
                              : "border-slate-300 bg-card text-ink hover:bg-slate-50"
                          }`}
                        >
                          {state.label}
                        </button>
                      );
                    })}
                    {item.engagement && (
                      <button
                        type="button"
                        aria-label={`Clear tracked state for ${item.title}`}
                        disabled={busyId === item.id}
                        onClick={() => void onClear(item)}
                        className="min-h-11 rounded-lg px-3 text-sm font-semibold text-red-700 transition-colors duration-150 hover:bg-red-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-600 disabled:opacity-50"
                      >
                        Clear
                      </button>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </SectionShell>
  );
}
