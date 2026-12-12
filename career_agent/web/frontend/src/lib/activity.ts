// Task 20: unified activity feed and profile-update suggestions. Both are
// derived server-side from persisted records; the browser renders them and can
// only dismiss a suggestion — accepting one is the user editing their profile.

export interface ActivityEntry {
  id: string;
  kind: string;
  kind_label: string;
  title: string;
  detail: string;
  occurred_at: string;
  href: string;
  source_title: string | null;
  source_url: string | null;
}

export interface ProfileSuggestion {
  id: string;
  field: string;
  field_label: string;
  proposed_value: string;
  evidence: string;
  occurred_at: string;
  reason: string;
  source_title: string | null;
  source_url: string | null;
  origin: string;
}

export interface ActivityFeed {
  entries: ActivityEntry[];
  timeline_total: number;
  timeline_limit: number;
  by_kind: Record<string, number>;
  suggestions: ProfileSuggestion[];
  suggestions_dismissed: number;
  suggestions_note: string;
  profile_reviewed_at: string | null;
  mock: boolean;
}

// Server timestamps are UTC ISO strings; render them verbatim (no locale or
// timezone guessing) and say so when one is missing.
export function formatWhen(value: string | null): string {
  if (!value) return "Time not recorded";
  const trimmed = value.trim();
  if (trimmed.length < 10) return trimmed;
  return `${trimmed.slice(0, 10)} ${trimmed.slice(11, 16)} UTC`.trim();
}
