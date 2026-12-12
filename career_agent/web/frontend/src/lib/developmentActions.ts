// Task 19: reviewed development actions. Every item carries its own provenance
// (publisher, source label, canonical HTTPS link), the expected outcome, and the
// recorded gap it addresses with an explanation. The catalog is a reviewed local
// fixture set — live discovery is unavailable and the server says so in every
// payload — and engagement states are the user's own tracked records, never a
// readiness score.

export type ActionDifficulty = "beginner" | "intermediate" | "advanced";
export type ActionMode = "online" | "in-person";

export interface ActionEngagementState {
  value: string;
  label: string;
}

export interface ActionEngagement {
  action_id: string;
  action_type: string;
  state: string;
  state_label: string;
  done: boolean;
  note: string;
  created_at: string;
  updated_at: string;
}

export interface DevelopmentActionItem {
  id: string;
  action_type: string;
  action_type_label: string;
  title: string;
  publisher: string;
  source_title: string;
  url: string;
  expected_outcome: string;
  gap: string;
  gap_reason: string;
  language: string;
  difficulty: ActionDifficulty;
  duration_minutes: number;
  duration_note: string | null;
  mode: ActionMode;
  location: string | null;
  location_note: string | null;
  done_state: string;
  engagement_states: ActionEngagementState[];
  engagement: ActionEngagement | null;
}

export interface ActionTypeFacet {
  value: string;
  label: string;
  engagements: ActionEngagementState[];
}

export interface DevelopmentActionFilters {
  action_type: string | null;
  difficulty: ActionDifficulty | null;
  language: string | null;
  mode: ActionMode | null;
  max_duration_minutes: number | null;
}

export interface DevelopmentActionCatalog {
  actions: DevelopmentActionItem[];
  filters: {
    action_types: ActionTypeFacet[];
    difficulties: ActionDifficulty[];
    languages: string[];
    modes: ActionMode[];
    max_duration_minutes: { min: number; max: number };
  };
  applied_filters: DevelopmentActionFilters;
  engagement_states: ActionEngagementState[];
  summary: {
    catalog_total: number;
    filtered_total: number;
    engaged_total: number;
    engaged_by_state: Record<string, number>;
    note: string;
  };
  discovery: { available: boolean; reason: string };
  mock: boolean;
}

export interface EngagedAction {
  action_id: string;
  action_type: string;
  state: string;
  state_label: string;
  done: boolean;
  note: string;
  created_at: string;
  updated_at: string;
  action: DevelopmentActionItem | null;
  unavailable_reason: string | null;
}

export const DIFFICULTY_LABELS: Record<ActionDifficulty, string> = {
  beginner: "Beginner",
  intermediate: "Intermediate",
  advanced: "Advanced",
};

export const MODE_LABELS: Record<ActionMode, string> = {
  online: "Online",
  "in-person": "In person",
};

// Estimated effort, stated as an estimate — the catalog never implies precision
// it does not have.
export function formatDuration(minutes: number): string {
  if (minutes < 60) return `${minutes} min`;
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  return rest === 0 ? `${hours} h` : `${hours} h ${rest} min`;
}
