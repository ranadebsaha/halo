"use client";

import Link from "next/link";

import { useEffect, useState } from "react";

import { ArrowRight, CalendarDays, Inbox, List, Map as MapIcon, Route, ShieldAlert, Target, TrendingUp } from "lucide-react";

import Card from "@/components/ui/Card";

import StatusChip from "@/components/ui/StatusChip";

import { getCareerMap } from "@/lib/api";

import { formatWhen } from "@/lib/activity";
import { GOAL_SOURCE_LABELS, STAGE_EVIDENCE, type CareerMap } from "@/lib/careerMap";

type ViewMode = "map" | "outline";

export default function DashboardPage() {
  const [map, setMap] = useState<CareerMap | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [view, setView] = useState<ViewMode>("map");

  useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        const data = await getCareerMap();
        if (!cancelled) setMap(data);
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : "Could not load your career map.");
      }
    }
    load();
    return () => {
      cancelled = true;
    };
  }, []);

  if (error) {
    return (
      <main className="mx-auto w-full max-w-6xl px-4 py-8 sm:px-6">
        <h1 className="text-3xl font-semibold tracking-tight text-ink">Career Map</h1>
        <Card className="mt-6">
          <p role="alert" className="text-sm text-red-600">{error}</p>
        </Card>
      </main>
    );
  }

  if (!map) {
    return (
      <main className="mx-auto w-full max-w-6xl px-4 py-8 sm:px-6">
        <h1 className="text-3xl font-semibold tracking-tight text-ink">Career Map</h1>
        <p role="status" className="mt-4 text-sm text-slate-500">Loading your career map…</p>
      </main>
    );
  }

  const everythingEmpty = Object.values(map.empty).every(Boolean);

  return (
    <main className="mx-auto w-full max-w-6xl px-4 py-8 sm:px-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-3xl font-semibold tracking-tight text-ink">Career Map</h1>
          <p className="mt-2 max-w-2xl text-sm text-slate-500">
            Your workspace, derived only from your own saved records — profile, diagnostic, roadmap, and activity.
            Nothing here is invented, scored, or predicted.
          </p>
        </div>
        <div className="flex gap-2" role="group" aria-label="Career map view">
          <button
            type="button"
            aria-pressed={view === "map"}
            onClick={() => setView("map")}
            className={`inline-flex min-h-11 items-center gap-2 rounded-lg border px-3 py-2 text-sm font-semibold transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600 ${
              view === "map" ? "border-teal-600 bg-teal-50 text-teal-800" : "border-slate-300 bg-card text-ink hover:bg-slate-50"
            }`}
          >
            <MapIcon size={16} aria-hidden /> Map
          </button>
          <button
            type="button"
            aria-pressed={view === "outline"}
            onClick={() => setView("outline")}
            className={`inline-flex min-h-11 items-center gap-2 rounded-lg border px-3 py-2 text-sm font-semibold transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600 ${
              view === "outline" ? "border-teal-600 bg-teal-50 text-teal-800" : "border-slate-300 bg-card text-ink hover:bg-slate-50"
            }`}
          >
            <List size={16} aria-hidden /> Outline
          </button>
        </div>
      </div>

      {everythingEmpty && (
        <Card className="mt-6" aria-label="Empty career map">
          <h2 className="text-base font-semibold text-ink">Your career map is empty — and that is fine</h2>
          <p className="mt-2 text-sm text-slate-500">
            Start by reviewing your profile, then run the adaptive diagnostic. The map fills in only from evidence you
            actually save.
          </p>
          <Link
            href="/onboarding"
            className="mt-4 inline-flex min-h-11 items-center gap-2 rounded-lg bg-teal-600 px-4 py-2.5 text-sm font-semibold text-white transition-colors duration-150 hover:bg-teal-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600 focus-visible:ring-offset-2 focus-visible:ring-offset-paper"
          >
            Start with your profile <ArrowRight size={16} aria-hidden />
          </Link>
        </Card>
      )}

      {/* The one next action is the page's main priority: it sits above the
          map, full width, before any supporting detail. */}
      <Card aria-label="Next action" className="mt-6 border-teal-600 bg-teal-50/60 ring-1 ring-teal-600">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex min-w-0 items-start gap-3">
            <span className="flex min-h-11 min-w-11 shrink-0 items-center justify-center rounded-full bg-teal-600 text-white">
              <Route size={20} aria-hidden />
            </span>
            <div className="min-w-0">
              <p className="text-xs font-semibold uppercase tracking-wide text-teal-800">Do this next</p>
              <h2 className="mt-1 break-words text-xl font-semibold text-ink">{map.next_action.label}</h2>
              <p className="mt-1 text-sm text-slate-600">{map.next_action.reason}</p>
            </div>
          </div>
          <Link
            href={map.next_action.href}
            className="inline-flex min-h-12 shrink-0 items-center gap-2 rounded-lg bg-teal-600 px-5 py-3 text-base font-semibold text-white transition-colors duration-150 hover:bg-teal-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600 focus-visible:ring-offset-2"
          >
            Open <ArrowRight size={18} aria-hidden />
          </Link>
        </div>
      </Card>

      <div className="mt-8 grid gap-6 lg:grid-cols-[minmax(0,1fr)_320px]">
        <div className="flex min-w-0 flex-col gap-6">
          <section aria-label="Career map stages">
            {view === "map" ? (
              <ol aria-label="Career map stages" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
                {map.stages.map((stage, index) => (
                  <li key={stage.key}>
                    <Card
                      className={`h-full ${stage.current ? "border-teal-600 ring-1 ring-teal-600" : ""}`}
                      aria-label={`Stage ${index + 1}: ${stage.label}${stage.current ? " (current)" : ""}`}
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <h2 className="min-w-0 text-sm font-semibold text-ink">
                          {index + 1}. {stage.label}
                        </h2>
                        <StatusChip tone={stage.done ? "positive" : stage.current ? "warning" : "neutral"}>
                          {stage.done ? "On record" : stage.current ? "Current" : "Not yet"}
                        </StatusChip>
                      </div>
                      <p className="mt-1 text-xs text-slate-500">{stage.description}</p>
                      <p className="mt-2 break-words text-xs text-slate-600">{STAGE_EVIDENCE[stage.key](map)}</p>
                    </Card>
                  </li>
                ))}
              </ol>
            ) : (
              <Card aria-label="Career map outline">
                <ol aria-label="Career map outline" className="flex flex-col gap-3">
                  {map.stages.map((stage, index) => (
                    <li key={stage.key} className="flex flex-wrap items-baseline gap-2 text-sm">
                      <span className="font-semibold text-ink">
                        {index + 1}. {stage.label}
                      </span>
                      <StatusChip tone={stage.done ? "positive" : stage.current ? "warning" : "neutral"}>
                        {stage.done ? "On record" : stage.current ? "Current" : "Not yet"}
                      </StatusChip>
                      <span className="break-words text-xs text-slate-500">{stage.description} — {STAGE_EVIDENCE[stage.key](map)}</span>
                    </li>
                  ))}
                </ol>
              </Card>
            )}
          </section>

          <section className="grid gap-6">
            <Card aria-label="Confirmed goal">
              <div className="flex items-center gap-2">
                <Target size={18} aria-hidden className="text-teal-700" />
                <h2 className="text-base font-semibold text-ink">Goal</h2>
              </div>
              {map.goal ? (
                <>
                  <p className="mt-2 break-words text-sm font-medium text-ink">{map.goal.value}</p>
                  <p className="mt-1 text-xs text-slate-500">{GOAL_SOURCE_LABELS[map.goal.source]}</p>
                </>
              ) : (
                <div className="mt-2">
                  <p className="text-sm text-slate-500">No goal on record yet.</p>
                  <Link href="/targets" className="mt-1 inline-block text-sm font-semibold text-teal-700 underline hover:text-teal-800">
                    Set a target or run career discovery
                  </Link>
                </div>
              )}
            </Card>
          </section>

          <Card aria-label="Evidence-linked gaps">
            <div className="flex items-center gap-2">
              <ShieldAlert size={18} aria-hidden className="text-teal-700" />
              <h2 className="text-base font-semibold text-ink">Evidence-linked gaps</h2>
            </div>
            {map.gaps.length === 0 ? (
              <div className="mt-2">
                <p className="text-sm text-slate-500">
                  No gaps recorded yet — complete a diagnostic and the dimensions without fully detailed answers appear here.
                </p>
                <Link href="/resume" className="mt-1 inline-block text-sm font-semibold text-teal-700 underline hover:text-teal-800">
                  Run the adaptive diagnostic
                </Link>
              </div>
            ) : (
              <ul className="mt-3 flex flex-col gap-2">
                {map.gaps.map((gap) => (
                  <li key={gap.id} className="rounded-lg border border-slate-200 bg-paper px-3 py-2 text-sm">
                    <span className="font-semibold text-ink">{gap.label}</span>
                    <StatusChip tone={gap.level === "partially_evidenced" ? "warning" : "neutral"} className="ml-2">
                      {gap.level === "partially_evidenced" ? "Partially evidenced" : "Not evidenced yet"}
                    </StatusChip>
                    <p className="mt-1 text-xs text-slate-500">{gap.note} (session #{gap.session_id})</p>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card aria-label="Actions">
            <div className="flex items-center gap-2">
              <List size={18} aria-hidden className="text-teal-700" />
              <h2 className="text-base font-semibold text-ink">Actions from your roadmap</h2>
            </div>
            {map.actions.length === 0 ? (
              <div className="mt-2">
                <p className="text-sm text-slate-500">No roadmap actions saved yet.</p>
                <Link href="/roadmap" className="mt-1 inline-block text-sm font-semibold text-teal-700 underline hover:text-teal-800">
                  Open the roadmap
                </Link>
              </div>
            ) : (
              <ul className="mt-3 flex flex-col gap-2">
                {map.actions.map((action) => (
                  <li key={action.id} className="rounded-lg border border-slate-200 bg-paper px-3 py-2 text-sm">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className={`font-semibold ${action.done ? "text-slate-500 line-through" : "text-ink"}`}>{action.title}</span>
                      <StatusChip tone={action.done ? "positive" : "neutral"}>{action.done ? "Done" : "Open"}</StatusChip>
                    </div>
                    {action.source_title && (
                      <p className="mt-1 text-xs text-slate-500">
                        Source:{" "}
                        {action.source_url ? (
                          <a href={action.source_url} target="_blank" rel="noreferrer" className="text-teal-700 underline hover:text-teal-800">
                            {action.source_title}
                          </a>
                        ) : (
                          action.source_title
                        )}
                      </p>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card aria-label="Progress">
            <div className="flex items-center gap-2">
              <TrendingUp size={18} aria-hidden className="text-teal-700" />
              <h2 className="text-base font-semibold text-ink">Progress (transparent counts)</h2>
            </div>
            <ul className="mt-3 flex flex-col gap-1 text-sm text-ink" aria-label="Progress counts">
              <li>Roadmap actions completed: {map.progress.roadmap_done} of {map.progress.roadmap_total}</li>
              <li>Diagnostic sessions completed: {map.progress.diagnostics_completed} of {map.progress.diagnostics_total}</li>
              <li>Applications tracked: {map.progress.applications_total}</li>
              <li>Saved events: {map.progress.events_total} · Open opportunities: {map.progress.open_opportunities}</li>
            </ul>
            <p className="mt-3 text-xs text-slate-500">{map.progress.note}</p>
          </Card>

          <Card aria-label="Grounded recommendations">
            <h2 className="text-base font-semibold text-ink">Recommendations already on record</h2>
            {map.recommendations.length === 0 ? (
              <div className="mt-2">
                <p className="text-sm text-slate-500">
                  No recommendations yet. Career-discovery results appear here, attributed to the session that produced them.
                </p>
                <Link href="/resume" className="mt-1 inline-block text-sm font-semibold text-teal-700 underline hover:text-teal-800">
                  Run career discovery
                </Link>
              </div>
            ) : (
              <ol className="mt-3 flex flex-col gap-3">
                {map.recommendations.map((rec) => (
                  <li key={rec.id} className="rounded-lg border border-slate-200 bg-paper px-3 py-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-sm font-semibold text-ink">
                        {rec.rank}. {rec.family}
                      </span>
                      {rec.confirmed && <StatusChip tone="positive">Confirmed goal</StatusChip>}
                      <span className="text-xs text-slate-500">from diagnostic session #{rec.session_id}</span>
                    </div>
                    <ul className="mt-1 list-disc pl-5 text-xs text-slate-600" aria-label={`Evidence for ${rec.family}`}>
                      {rec.why.map((item, index) => (
                        <li key={index}>{item}</li>
                      ))}
                    </ul>
                  </li>
                ))}
              </ol>
            )}
          </Card>
        </div>

        <aside aria-label="Activity and saved records" className="flex flex-col gap-6">
          <Card aria-label="Activity summary">
            <div className="flex items-center gap-2">
              <Inbox size={18} aria-hidden className="text-teal-700" />
              <h2 className="text-base font-semibold text-ink">Activity</h2>
            </div>
            {map.empty.activity ? (
              <div className="mt-2">
                <p className="text-sm text-slate-500">No applications, events, or saved opportunities yet.</p>
                <Link href="/activity" className="mt-1 inline-block text-sm font-semibold text-teal-700 underline hover:text-teal-800">
                  Open the activity tracker
                </Link>
              </div>
            ) : (
              <ul className="mt-3 flex flex-col gap-2">
                {map.activity.applications.map((app) => (
                  <li key={app.id} className="rounded-lg border border-slate-200 bg-paper px-3 py-2 text-sm">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-ink">{app.title}</span>
                      <StatusChip tone="neutral">{app.status}</StatusChip>
                    </div>
                    {app.organization && <p className="mt-0.5 text-xs text-slate-500">{app.organization}</p>}
                  </li>
                ))}
                {map.activity.events.map((event) => (
                  <li key={event.id} className="rounded-lg border border-slate-200 bg-paper px-3 py-2 text-sm">
                    <div className="flex items-center gap-2">
                      <CalendarDays size={14} aria-hidden className="text-slate-500" />
                      <span className="font-semibold text-ink">{event.title}</span>
                    </div>
                    <p className="mt-0.5 text-xs text-slate-500">{formatWhen(event.start)}</p>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card aria-label="Open opportunities">
            <h2 className="text-base font-semibold text-ink">Open opportunities</h2>
            {map.activity.opportunities_open.length === 0 ? (
              <p className="mt-2 text-sm text-slate-500">No open opportunities saved. Only records you store are shown.</p>
            ) : (
              <ul className="mt-3 flex flex-col gap-2">
                {map.activity.opportunities_open.map((opp) => (
                  <li key={opp.id} className="rounded-lg border border-slate-200 bg-paper px-3 py-2 text-sm">
                    <span className="font-semibold text-ink">{opp.title}</span>
                    {opp.organization && <p className="mt-0.5 text-xs text-slate-500">{opp.organization}</p>}
                    {opp.source_title && (
                      <p className="mt-1 text-xs text-slate-500">
                        Source:{" "}
                        {opp.source_url ? (
                          <a href={opp.source_url} target="_blank" rel="noreferrer" className="text-teal-700 underline hover:text-teal-800">
                            {opp.source_title}
                          </a>
                        ) : (
                          opp.source_title
                        )}
                      </p>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </aside>
      </div>
    </main>
  );
}
