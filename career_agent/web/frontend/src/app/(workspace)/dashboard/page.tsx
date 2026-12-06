"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { ArrowRight, CalendarDays, Inbox } from "lucide-react";

import Card from "@/components/ui/Card";
import StatusChip from "@/components/ui/StatusChip";
import {
  getOnboarding,
  getProfile,
  listDiagnosticAttempts,
  listEvents,
  listOpportunities,
  listRoadmap,
  listTargets,
} from "@/lib/api";
import type {
  DiagnosticAttempt,
  EventRecord,
  OnboardingRecord,
  OpportunityRecord,
  ProfileRecord,
  RoadmapItem,
  TargetRecord,
} from "@/lib/api";
import { NAV_LINKS } from "@/lib/navigation";

const DESCRIPTIONS: Record<string, string> = {
  "/dashboard": "Your workspace overview.",
  "/targets": "Your editable career intention, target roles, and target companies.",
  "/onboarding": "Resume selection (metadata only), editable mock extraction, and goal questions.",
  "/guidance": "Evidence-grounded career guidance from supplied source context only.",
  "/resume": "Resume review against a target role with 3-4 scenario diagnostic questions.",
  "/roadmap": "Your source-grounded action checklist with reversible completion tracking.",
  "/jobs": "Exact skill gaps between a resume and supplied job descriptions.",
  "/calendar": "Calendar event editor with strict JSON payload, .ics download, and saved events.",
  "/activity": "Application and participation tracker with status updates.",
  "/mail": "Recruiter/organizer mail triage with a 48-hour preparation checklist.",
  "/posts": "Distinct LinkedIn and X drafts for selections, offers, and wins.",
};

interface DashboardData {
  profile: ProfileRecord;
  targets: TargetRecord[];
  onboarding: OnboardingRecord;
  diagnostics: DiagnosticAttempt[];
  roadmap: RoadmapItem[];
  opportunities: OpportunityRecord[];
  events: EventRecord[];
}

export default function DashboardPage() {
  const [data, setData] = useState<DashboardData | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        const [profile, targets, onboarding, diagnostics, roadmap, opportunities, events] = await Promise.all([
          getProfile(),
          listTargets(),
          getOnboarding(),
          listDiagnosticAttempts(),
          listRoadmap(),
          listOpportunities(),
          listEvents(),
        ]);
        if (!cancelled) setData({ profile, targets, onboarding, diagnostics, roadmap, opportunities, events });
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : "Could not load your dashboard.");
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
        <h1 className="text-3xl font-semibold tracking-tight text-ink">RDS Career Atlas</h1>
        <Card className="mt-6">
          <p role="alert" className="text-sm text-red-600">{error}</p>
        </Card>
      </main>
    );
  }

  if (!data) {
    return (
      <main className="mx-auto w-full max-w-6xl px-4 py-8 sm:px-6">
        <h1 className="text-3xl font-semibold tracking-tight text-ink">RDS Career Atlas</h1>
        <p role="status" className="mt-4 text-sm text-slate-500">Loading your workspace…</p>
      </main>
    );
  }

  const { profile, targets, onboarding, diagnostics, roadmap, opportunities, events } = data;
  const doneCount = roadmap.filter((item) => item.done).length;
  const nextRoadmap = roadmap.find((item) => !item.done);
  const hasIntention = targets.length > 0 || Boolean(profile.goal?.trim());
  const ONBOARDING_KEYS = ["target_role", "work_mode", "preparation_focus"];
  const onboardingComplete = ONBOARDING_KEYS.every((key) => Boolean(onboarding.answers?.[key]?.trim()));
  // Workflow order: (a) targets/intention -> Target Workspace, (b) onboarding answers
  // -> Onboarding, (c) diagnostic -> Resume Diagnostic, (d) an incomplete roadmap item
  // only counts once the diagnostic flow genuinely exists (attempts recorded).
  const nextAction = !hasIntention
    ? { label: "Add a target role, company, or career intention", href: "/targets" }
    : !onboardingComplete
      ? { label: "Complete the goal questions in onboarding", href: "/onboarding" }
      : diagnostics.length > 0 && nextRoadmap
        ? { label: `Complete roadmap item: ${nextRoadmap.title}`, href: "/roadmap" }
        : { label: "Start the resume diagnostic", href: "/resume" };
  const openOpportunities = opportunities.filter((o) => o.status !== "closed");

  return (
    <main className="mx-auto w-full max-w-6xl px-4 py-8 sm:px-6">
      <h1 className="text-3xl font-semibold tracking-tight text-ink">RDS Career Atlas</h1>
      <p className="mt-2 max-w-2xl text-sm text-slate-500">
        Private dashboard for your goal-first career workspace. Everything below comes from your own
        saved records — nothing is invented on your behalf.
      </p>

      <div className="mt-8 grid gap-6 lg:grid-cols-[minmax(0,1fr)_320px]">
        <div className="flex min-w-0 flex-col gap-6">
          <section aria-label="Overview" className="grid gap-4 sm:grid-cols-3">
            <Card>
              <h2 className="text-sm font-medium text-slate-500">Targets</h2>
              <p className="mt-1 text-2xl font-semibold text-ink">{targets.length}</p>
              <p className="mt-1 text-xs text-slate-500">
                {targets.length === 0 ? "No target roles or companies yet." : "roles and companies saved"}
              </p>
            </Card>
            <Card>
              <h2 className="text-sm font-medium text-slate-500">Roadmap progress</h2>
              <p className="mt-1 text-2xl font-semibold text-ink">
                {doneCount}/{roadmap.length}
              </p>
              <p className="mt-1 text-xs text-slate-500">
                {roadmap.length === 0 ? "No roadmap items yet." : "items completed"}
              </p>
            </Card>
            <Card>
              <h2 className="text-sm font-medium text-slate-500">Career goal</h2>
              <p className="mt-1 text-sm font-medium text-ink">{profile.goal?.trim() ? profile.goal : "Not set yet"}</p>
              <p className="mt-1 text-xs text-slate-500">{profile.work_mode ? `Work mode: ${profile.work_mode}` : "Add your intention in Target Workspace"}</p>
            </Card>
          </section>

          <Card aria-label="Next action">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-semibold text-ink">Next action</h2>
                <p className="mt-1 text-sm text-slate-600">{nextAction.label}</p>
              </div>
              <Link
                href={nextAction.href}
                className="inline-flex min-h-11 items-center gap-2 rounded-lg bg-teal-600 px-4 py-2.5 text-sm font-semibold text-white transition-colors duration-150 hover:bg-teal-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600 focus-visible:ring-offset-2 focus-visible:ring-offset-paper"
              >
                Open
                <ArrowRight size={16} aria-hidden />
              </Link>
            </div>
          </Card>

          <section aria-label="Workspace sections" className="grid gap-4 sm:grid-cols-2">
            {NAV_LINKS.filter((link) => link.href !== "/dashboard").map((link) => (
              <Link key={link.href} href={link.href}>
                <Card className="h-full transition-colors duration-150 hover:border-teal-600">
                  <h2 className="text-base font-semibold text-ink">{link.label}</h2>
                  <p className="mt-1 text-sm text-slate-500">{DESCRIPTIONS[link.href]}</p>
                </Card>
              </Link>
            ))}
          </section>
        </div>

        <aside aria-label="Opportunities and events" className="flex flex-col gap-6">
          <Card aria-label="Saved opportunities">
            <div className="flex items-center gap-2">
              <Inbox size={18} aria-hidden className="text-teal-700" />
              <h2 className="text-base font-semibold text-ink">Opportunities</h2>
            </div>
            {openOpportunities.length === 0 ? (
              <p className="mt-2 text-sm text-slate-500">
                No open opportunities saved. Only verified records you store are shown here.
              </p>
            ) : (
              <ul className="mt-3 flex flex-col gap-3">
                {openOpportunities.map((opp) => (
                  <li key={opp.id} className="rounded-lg border border-slate-200 bg-paper p-3">
                    <div className="flex items-center justify-between gap-2">
                      <p className="text-sm font-semibold text-ink">{opp.title}</p>
                      <StatusChip tone="neutral">{opp.kind}</StatusChip>
                    </div>
                    {opp.organization && <p className="mt-0.5 text-xs text-slate-500">{opp.organization}</p>}
                    {opp.date && <p className="mt-0.5 text-xs text-slate-500">{opp.date}</p>}
                    {opp.url && (
                      <a
                        href={opp.url}
                        target="_blank"
                        rel="noreferrer"
                        className="mt-1 inline-block text-xs font-medium text-teal-700 underline hover:text-teal-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600"
                      >
                        Opportunity link
                      </a>
                    )}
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

          <Card aria-label="Saved events">
            <div className="flex items-center gap-2">
              <CalendarDays size={18} aria-hidden className="text-teal-700" />
              <h2 className="text-base font-semibold text-ink">Events</h2>
            </div>
            {events.length === 0 ? (
              <p className="mt-2 text-sm text-slate-500">No events saved yet.</p>
            ) : (
              <ul className="mt-3 flex flex-col gap-3">
                {events.map((event) => (
                  <li key={event.id} className="rounded-lg border border-slate-200 bg-paper p-3">
                    <p className="text-sm font-semibold text-ink">{event.title}</p>
                    <p className="mt-0.5 text-xs text-slate-500">
                      {event.start}
                      {event.location ? ` · ${event.location}` : ""}
                    </p>
                    {event.url && (
                      <a
                        href={event.url}
                        target="_blank"
                        rel="noreferrer"
                        className="mt-1 inline-block text-xs font-medium text-teal-700 underline hover:text-teal-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600"
                      >
                        Event link
                      </a>
                    )}
                    {event.source_title && (
                      <p className="mt-1 text-xs text-slate-500">
                        Source:{" "}
                        {event.source_url ? (
                          <a href={event.source_url} target="_blank" rel="noreferrer" className="text-teal-700 underline hover:text-teal-800">
                            {event.source_title}
                          </a>
                        ) : (
                          event.source_title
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
