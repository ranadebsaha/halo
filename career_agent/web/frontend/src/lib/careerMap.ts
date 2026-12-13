// Task 18: career-map state. The server derives everything from persisted,
// user-scoped evidence (reviewed profile, confirmed goal, diagnostic
// sessions/results, roadmap items, activity records); the browser only renders
// it and never invents progress, gaps, or recommendations.

export interface CareerMapStage {
  key: "profile" | "goal" | "diagnostic" | "plan" | "activity";
  label: string;
  description: string;
  done: boolean;
  current: boolean;
}

export interface CareerMapGoal {
  value: string;
  source: "confirmed_diagnostic" | "profile" | "target";
}

export interface CareerMapDiagnostic {
  id: number;
  mode: "career_discovery" | "goal_diagnostic";
  status: "in_progress" | "completed";
  target_role: string | null;
  started_at: string;
  completed_at: string | null;
  confirmed_goal: string | null;
  dimensions: { key: string; label: string; level: string }[] | null;
  career_paths: unknown[] | null;
}

export interface CareerMapGap {
  id: string;
  session_id: number;
  mode: string;
  dimension_key: string;
  label: string;
  level: string;
  note: string;
}

export interface CareerMapAction {
  id: number;
  title: string;
  done: boolean;
  completed_at: string | null;
  created_at: string;
  source_title: string | null;
  source_url: string | null;
}

export interface CareerMapRecommendation {
  kind: "career_path";
  session_id: number;
  rank: number;
  id: string;
  family: string;
  why: string[];
  evidence_gaps: string[];
  confirmed: boolean;
}

export interface CareerMapProgress {
  roadmap_done: number;
  roadmap_total: number;
  diagnostics_completed: number;
  diagnostics_total: number;
  applications_total: number;
  applications_by_status: Record<string, number>;
  events_total: number;
  open_opportunities: number;
  note: string;
}

export interface CareerMapActivity {
  applications: { id: number; title: string; organization: string; status: string; date: string; url: string }[];
  events: { id: number; title: string; start: string; source_title: string | null; source_url: string | null }[];
  opportunities_open: { id: number; title: string; organization: string; kind: string; source_title: string | null; source_url: string | null }[];
  mail_triage_total: number;
  social_drafts_total: number;
}

export interface CareerMap {
  profile_reviewed: boolean;
  reviewed_at: string | null;
  profile_summary: {
    full_name: string | null;
    location: string | null;
    experience_level: string | null;
    work_mode: string | null;
    skills: string[];
    target_roles: string[];
    target_companies: string[];
  };
  goal: CareerMapGoal | null;
  stages: CareerMapStage[];
  current_stage: string;
  diagnostics: CareerMapDiagnostic[];
  gaps: CareerMapGap[];
  actions: CareerMapAction[];
  progress: CareerMapProgress;
  recommendations: CareerMapRecommendation[];
  activity: CareerMapActivity;
  next_action: { label: string; href: string; reason: string };
  empty: { profile: boolean; goal: boolean; diagnostic: boolean; roadmap: boolean; activity: boolean };
  mock: boolean;
}

export const GOAL_SOURCE_LABELS: Record<CareerMapGoal["source"], string> = {
  confirmed_diagnostic: "Confirmed by you in a career-discovery diagnostic",
  profile: "From your reviewed profile",
  target: "From your saved target roles",
};

const MONTH_NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

// Server timestamps are UTC ISO strings (2026-12-13T10:26:35.662769+00:00).
// Render only the calendar day, read verbatim from the string so no timezone
// shift can move it: "13 Dec 2026". A raw ISO string is long, wraps badly and
// overflows narrow cards, so it must never reach the UI.
export function formatRecordedDate(value: string | null): string {
  if (!value) return "";
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(value.trim());
  if (!match) return value.trim().slice(0, 10);
  const month = MONTH_NAMES[Number(match[2]) - 1];
  if (!month) return value.trim().slice(0, 10);
  return `${Number(match[3])} ${month} ${match[1]}`;
}

export const STAGE_EVIDENCE: Record<string, (map: CareerMap) => string> = {
  profile: (map) =>
    map.profile_reviewed ? `Reviewed ${formatRecordedDate(map.reviewed_at)}`.trim() : "Not reviewed yet",
  goal: (map) => (map.goal ? map.goal.value : "No goal on record"),
  diagnostic: (map) =>
    map.progress.diagnostics_completed > 0
      ? `${map.progress.diagnostics_completed} of ${map.progress.diagnostics_total} sessions completed`
      : "No completed session yet",
  plan: (map) => `${map.progress.roadmap_done} of ${map.progress.roadmap_total} actions completed`,
  activity: (map) =>
    `${map.progress.applications_total} applications · ${map.progress.events_total} events · ${map.progress.open_opportunities} open opportunities`,
};
