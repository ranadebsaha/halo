import type {
  CalendarRequest,
  CalendarResponse,
  ChatRequest,
  ChatResponse,
  HealthResponse,
  JobMatchRequest,
  JobMatchResponse,
  MailTriageRequest,
  MailTriageResponse,
  PostsDraftRequest,
  PostsDraftResponse,
  ResumeDiagnoseRequest,
  ResumeDiagnoseResponse,
} from "./types";

// One consistent local host pair: frontend http://localhost:3000, backend
// http://localhost:8000 (same-site, so the HttpOnly mock cookie works reliably).
const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

async function post<TRequest, TResponse>(path: string, body: TRequest): Promise<TResponse> {
  const response = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "include", // sends the HttpOnly local mock-session cookie; never any identity field
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    let detail = `Request failed with status ${response.status}`;
    try {
      const body = await response.json();
      if (typeof body?.detail === "string") detail = body.detail;
    } catch {
      // keep the status-based message
    }
    throw new Error(detail);
  }
  return (await response.json()) as TResponse;
}

export function getHealth(): Promise<HealthResponse> {
  return fetch(`${API_BASE}/api/health`, { credentials: "include" }).then((r) => {
    if (!r.ok) throw new Error(`Health check failed with status ${r.status}`);
    return r.json() as Promise<HealthResponse>;
  });
}

// Authoritative session check used by the route guard and account menu.
export function getAuthMe(): Promise<{ name: string; email: string }> {
  return fetch(`${API_BASE}/api/auth/me`, { credentials: "include" }).then((r) => {
    if (!r.ok) throw new Error(`Session check failed with status ${r.status}`);
    return r.json() as Promise<{ name: string; email: string }>;
  });
}

export function signOut(): Promise<{ signed_out: boolean }> {
  return post<Record<string, never>, { signed_out: boolean }>("/api/auth/sign-out", {});
}

// Starts the real backend Google OAuth authorization flow (full-page navigation).
export function googleStartUrl(next?: string): string {
  const suffix = next ? `?next=${encodeURIComponent(next)}` : "";
  return `${API_BASE}/api/auth/google/start${suffix}`;
}

async function get<TResponse>(path: string): Promise<TResponse> {
  const response = await fetch(`${API_BASE}${path}`, { credentials: "include" });
  if (!response.ok) {
    let detail = `Request failed with status ${response.status}`;
    try {
      const body = await response.json();
      if (typeof body?.detail === "string") detail = body.detail;
    } catch {
      // keep the status-based message
    }
    throw new Error(detail);
  }
  return (await response.json()) as TResponse;
}

async function del(path: string): Promise<void> {
  const response = await fetch(`${API_BASE}${path}`, { method: "DELETE", credentials: "include" });
  if (!response.ok && response.status !== 204) {
    let detail = `Request failed with status ${response.status}`;
    try {
      const body = await response.json();
      if (typeof body?.detail === "string") detail = body.detail;
    } catch {
      // keep the status-based message
    }
    throw new Error(detail);
  }
}

async function put<TRequest, TResponse>(path: string, body: TRequest): Promise<TResponse> {
  const response = await fetch(`${API_BASE}${path}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    let detail = `Request failed with status ${response.status}`;
    try {
      const body = await response.json();
      if (typeof body?.detail === "string") detail = body.detail;
    } catch {
      // keep the status-based message
    }
    throw new Error(detail);
  }
  return (await response.json()) as TResponse;
}

async function patch<TRequest, TResponse>(path: string, body: TRequest): Promise<TResponse> {
  const response = await fetch(`${API_BASE}${path}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    let detail = `Request failed with status ${response.status}`;
    try {
      const body = await response.json();
      if (typeof body?.detail === "string") detail = body.detail;
    } catch {
      // keep the status-based message
    }
    throw new Error(detail);
  }
  return (await response.json()) as TResponse;
}

// Task 5: resume metadata ONLY — no file content is ever sent.
export interface ResumeMetadataRecord {
  id: number;
  file_name: string;
  file_type: string;
  size_bytes: number;
  extraction_status: string;
  created_at: string;
}

export function saveResumeMetadata(body: {
  file_name: string;
  file_type: string;
  size_bytes: number;
  extraction_status: "pending" | "mock-extracted";
}): Promise<ResumeMetadataRecord> {
  return post<typeof body, ResumeMetadataRecord>("/api/records/resume-metadata", body);
}

export interface ProfileRecord {
  user_id: number;
  headline: string | null;
  location: string | null;
  goal: string | null;
  work_mode: string | null;
  preparation_focus: string | null;
}

export function getProfile(): Promise<ProfileRecord> {
  return get<ProfileRecord>("/api/records/profile");
}

export function saveProfile(body: {
  headline?: string | null;
  location?: string | null;
  goal?: string | null;
  work_mode?: string | null;
  preparation_focus?: string | null;
}) {
  return put<typeof body, ProfileRecord>("/api/records/profile", body);
}

export interface TargetRecord {
  id: number;
  kind: "role" | "company";
  value: string;
  created_at: string;
}

export function listTargets(): Promise<TargetRecord[]> {
  return get<TargetRecord[]>("/api/records/targets");
}

export function addTarget(body: { kind: "role" | "company"; value: string }): Promise<TargetRecord> {
  return post<typeof body, TargetRecord>("/api/records/targets", body);
}

export function deleteTarget(id: number): Promise<void> {
  return del(`/api/records/targets/${id}`);
}

export type SourceKind = "job" | "event" | "course" | "video" | "practice" | "other";

// A source is a user-supplied reference saved by the candidate themselves.
// It is labelled as such in the UI and is never claimed as web-verified.
export interface SourceRecord {
  id: number;
  kind: SourceKind;
  title: string;
  url: string;
  note: string;
  created_at: string;
}

export function listSources(): Promise<SourceRecord[]> {
  return get<SourceRecord[]>("/api/records/sources");
}

export function addSource(body: {
  kind: SourceKind;
  title: string;
  url: string;
  note?: string;
}): Promise<SourceRecord> {
  return post<typeof body, SourceRecord>("/api/records/sources", body);
}

export function deleteSource(id: number): Promise<void> {
  return del(`/api/records/sources/${id}`);
}

// A roadmap item's provenance is always one of the user's own saved sources
// (source_id); source_title/source_url come from that joined record and are
// null when the source was deleted — nothing is invented.
export interface RoadmapItem {
  id: number;
  title: string;
  source_id: number | null;
  done: number;
  created_at: string;
  completed_at: string | null;
  source_title: string | null;
  source_url: string | null;
}

export function listRoadmap(): Promise<RoadmapItem[]> {
  return get<RoadmapItem[]>("/api/records/roadmap");
}

export function addRoadmapItem(body: { title: string; source_id: number }): Promise<RoadmapItem> {
  return post<typeof body, RoadmapItem>("/api/records/roadmap", body);
}

export function setRoadmapDone(id: number, done: boolean): Promise<RoadmapItem> {
  return patch<{ done: boolean }, RoadmapItem>(`/api/records/roadmap/${id}`, { done });
}

export function deleteRoadmapItem(id: number): Promise<void> {
  return del(`/api/records/roadmap/${id}`);
}

export interface OpportunityRecord {
  id: number;
  title: string;
  organization: string;
  kind: string;
  status: string;
  url: string;
  date: string;
  note: string;
  source_id: number | null;
  source_title: string | null;
  source_url: string | null;
}

export function listOpportunities(): Promise<OpportunityRecord[]> {
  return get<OpportunityRecord[]>("/api/records/opportunities");
}

export interface EventRecord {
  id: number;
  title: string;
  start: string;
  end: string;
  location: string;
  url: string;
  reminder_minutes: number;
  source_id: number | null;
  source_title: string | null;
  source_url: string | null;
  created_at: string;
}

export function listEvents(): Promise<EventRecord[]> {
  return get<EventRecord[]>("/api/records/events");
}

export function addEvent(body: {
  title: string;
  start: string;
  end: string;
  location?: string;
  url?: string;
  reminder_minutes?: number;
  source_id?: number | null;
}): Promise<EventRecord> {
  return post<typeof body, EventRecord>("/api/records/events", body);
}

export function deleteEvent(id: number): Promise<void> {
  return del(`/api/records/events/${id}`);
}

// Builds the validated .ics download URL for a stored event (same schema the
// backend validates on GET /api/calendar/ics).
export function icsUrlForEvent(event: {
  title: string;
  start: string;
  end: string;
  location?: string;
  url?: string;
  reminder_minutes: number;
  notes?: string;
}): string {
  const params = new URLSearchParams({
    title: event.title,
    start: event.start,
    end: event.end,
    location: event.location ?? "",
    url: event.url ?? "",
    reminder_minutes: String(event.reminder_minutes),
    notes: event.notes ?? "",
  });
  return `${API_BASE}/api/calendar/ics?${params.toString()}`;
}

export type ApplicationStatus =
  | "applied"
  | "shortlisted"
  | "coding-test"
  | "interview"
  | "selected"
  | "rejected";

export interface ApplicationRecord {
  id: number;
  title: string;
  organization: string;
  status: ApplicationStatus;
  url: string;
  date: string;
  created_at: string;
}

export function listApplications(): Promise<ApplicationRecord[]> {
  return get<ApplicationRecord[]>("/api/records/applications");
}

export function addApplication(body: {
  title: string;
  organization: string;
  status: ApplicationStatus;
  url?: string;
  date?: string;
}): Promise<ApplicationRecord> {
  return post<typeof body, ApplicationRecord>("/api/records/applications", body);
}

export function updateApplicationStatus(id: number, status: ApplicationStatus): Promise<ApplicationRecord> {
  return patch<{ status: ApplicationStatus }, ApplicationRecord>(`/api/records/applications/${id}`, { status });
}

export function deleteApplication(id: number): Promise<void> {
  return del(`/api/records/applications/${id}`);
}

export interface MailTriageRecord {
  id: number;
  status: string;
  evidence: string[];
  message_ref: string;
  created_at: string;
}

export function listMailTriageRecords(): Promise<MailTriageRecord[]> {
  return get<MailTriageRecord[]>("/api/records/mail-triage");
}

export function saveMailTriageRecord(body: {
  status: string;
  evidence: string[];
  message_ref?: string;
}): Promise<MailTriageRecord> {
  return post<typeof body, MailTriageRecord>("/api/records/mail-triage", body);
}

export function deleteMailTriageRecord(id: number): Promise<void> {
  return del(`/api/records/mail-triage/${id}`);
}

export interface SocialDraftRecord {
  id: number;
  platform: "linkedin" | "x";
  content: string;
  created_at: string;
}

export function listSocialDrafts(): Promise<SocialDraftRecord[]> {
  return get<SocialDraftRecord[]>("/api/records/social-drafts");
}

export function saveSocialDraft(body: { platform: "linkedin" | "x"; content: string }): Promise<SocialDraftRecord> {
  return post<typeof body, SocialDraftRecord>("/api/records/social-drafts", body);
}

export function deleteSocialDraft(id: number): Promise<void> {
  return del(`/api/records/social-drafts/${id}`);
}

export function saveOnboarding(body: { answers: Record<string, string> }) {
  return put<typeof body, { user_id: number; answers: Record<string, string> }>("/api/records/onboarding", body);
}

export interface OnboardingRecord {
  user_id: number;
  answers: Record<string, string>;
}

export function getOnboarding(): Promise<OnboardingRecord> {
  return get("/api/records/onboarding");
}

export interface DiagnosticAttempt {
  id: number;
  role: string;
  answers: Record<string, string>;
  created_at: string;
}

export function listDiagnosticAttempts(): Promise<DiagnosticAttempt[]> {
  return get<DiagnosticAttempt[]>("/api/records/diagnostic-attempts");
}

export function saveDiagnosticAttempt(body: {
  role: string;
  answers: Record<string, string>;
}): Promise<DiagnosticAttempt> {
  return post<typeof body, DiagnosticAttempt>("/api/records/diagnostic-attempts", body);
}

export function chat(request: ChatRequest): Promise<ChatResponse> {
  return post<ChatRequest, ChatResponse>("/api/chat", request);
}

export function diagnoseResume(request: ResumeDiagnoseRequest): Promise<ResumeDiagnoseResponse> {
  return post<ResumeDiagnoseRequest, ResumeDiagnoseResponse>("/api/resume/diagnose", request);
}

export function matchJobs(request: JobMatchRequest): Promise<JobMatchResponse> {
  return post<JobMatchRequest, JobMatchResponse>("/api/jobs/match", request);
}

export function createCalendar(request: CalendarRequest): Promise<CalendarResponse> {
  return post<CalendarRequest, CalendarResponse>("/api/calendar", request);
}

export function triageMail(request: MailTriageRequest): Promise<MailTriageResponse> {
  return post<MailTriageRequest, MailTriageResponse>("/api/mail/triage", request);
}

export function draftPosts(request: PostsDraftRequest): Promise<PostsDraftResponse> {
  return post<PostsDraftRequest, PostsDraftResponse>("/api/posts/draft", request);
}

export function icsDownloadUrl(icsUrl: string): string {
  return `${API_BASE}${icsUrl}`;
}
