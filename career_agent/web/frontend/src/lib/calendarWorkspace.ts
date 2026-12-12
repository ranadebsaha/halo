// Task 23: calendar workspace views. The server derives the month grid, agenda,
// learning plans, and completion history from recorded dates only; the page
// renders them and never computes a date of its own.

export interface CalendarGridCell {
  date: string;
  day: number;
  in_month: boolean;
}

export interface CalendarMonth {
  value: string;
  label: string;
  days_in_month: number;
  grid: CalendarGridCell[];
  previous: string;
  next: string;
}

export interface CalendarEventEntry {
  kind: "event";
  id: number;
  title: string;
  start: string;
  end: string;
  day: string;
  location: string | null;
  source_title: string | null;
  source_url: string | null;
}

export interface CalendarPlan {
  kind: "roadmap" | "action";
  id: number | string;
  title: string;
  state: string;
  state_label: string;
  href: string;
  source_title: string | null;
  source_url: string | null;
  due: string | null;
  note: string;
}

export interface CalendarHistoryEntry {
  kind: "event" | "roadmap_completion" | "action_completion" | "diagnostic_completion";
  id: string;
  title: string;
  detail: string;
  occurred_at: string;
  href: string;
  source_title: string | null;
  source_url: string | null;
}

export interface CalendarUnscheduledEntry {
  kind: "event";
  id: number;
  title: string;
  start: string;
  end: string;
  note: string;
}

export interface CalendarWorkspace {
  month: CalendarMonth;
  months: string[];
  events_in_month: CalendarEventEntry[];
  agenda: CalendarEventEntry[];
  learning_plans: CalendarPlan[];
  history: CalendarHistoryEntry[];
  unscheduled: CalendarUnscheduledEntry[];
  counts: {
    events_total: number;
    events_in_month: number;
    upcoming: number;
    learning_plans: number;
    history: number;
    unscheduled: number;
  };
  notes: { clock: string; dates: string; sync: string };
  mock: boolean;
}

export const WEEKDAY_LABELS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"] as const;

export type CalendarView = "month" | "agenda" | "history";

export const CALENDAR_VIEWS: { value: CalendarView; label: string }[] = [
  { value: "month", label: "Month" },
  { value: "agenda", label: "Agenda" },
  { value: "history", label: "History" },
];

// Stored timestamps are UTC ISO strings; render the date part verbatim.
export function dayFromTimestamp(value: string | null): string {
  if (!value) return "Time not recorded";
  return value.length >= 10 ? value.slice(0, 10) : value;
}

export function timeFromTimestamp(value: string | null): string {
  if (!value || value.length < 16) return "";
  return value.slice(11, 16);
}
