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
  RoadmapSuggestRequest,
  RoadmapSuggestResponse,
  OnboardingState,
} from "./types";
import type { ProfileDraft, ResumeExtraction, ReviewedProfile } from "./profile";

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

export function addOpportunity(body: {
  title: string;
  organization: string;
  kind: string;
  status: string;
  url?: string;
  date?: string;
  note?: string;
}): Promise<OpportunityRecord> {
  return post<typeof body, OpportunityRecord>("/api/records/opportunities", body);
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

// Task 14: server-owned versioned onboarding state. Read to route the guided
// entry; advanced only through the server-validated transition endpoint.
export function getOnboardingState(): Promise<OnboardingState> {
  return get<OnboardingState>("/api/onboarding/state");
}

export function advanceOnboardingState(body: { step: string }): Promise<OnboardingState> {
  return post<typeof body, OnboardingState>("/api/onboarding/advance", body);
}

export function backOnboardingState(body: { step: string }): Promise<OnboardingState> {
  return post<typeof body, OnboardingState>("/api/onboarding/back", body);
}

// Task 15: reviewed profile + typed draft autosave + final atomic submit.
export function getReviewedProfile(): Promise<ReviewedProfile> {
  return get<ReviewedProfile>("/api/profile");
}

export function getProfileDraft(): Promise<{ draft: ProfileDraft | null; updated_at: string | null }> {
  return get("/api/profile/draft");
}

export function saveProfileDraft(draft: ProfileDraft): Promise<{ draft: ProfileDraft | null; updated_at: string | null }> {
  return put<typeof draft, { draft: ProfileDraft | null; updated_at: string | null }>("/api/profile/draft", draft);
}

export function submitProfile(draft: ProfileDraft): Promise<ReviewedProfile> {
  return post<typeof draft, ReviewedProfile>("/api/profile/submit", draft);
}

// Task 16: secure resume ingestion. The file bytes go only to the authenticated
// multipart upload endpoint; the response is the server-owned extraction draft
// (never raw text). `code` carries the stable machine-readable rejection reason.

export class ApiError extends Error {
  code?: string;
  status?: number;
}

export async function uploadResume(file: File): Promise<ResumeExtraction> {
  const form = new FormData();
  form.append("file", file);
  const response = await fetch(`${API_BASE}/api/resume/upload`, {
    method: "POST",
    credentials: "include",
    body: form,
  });
  if (!response.ok) {
    let detail = `Upload failed with status ${response.status}`;
    let code: string | undefined;
    try {
      const body = await response.json();
      if (typeof body?.detail === "string") detail = body.detail;
      if (typeof body?.code === "string") code = body.code;
    } catch {
      // keep the status-based message
    }
    const error = new ApiError(detail);
    error.code = code;
    error.status = response.status;
    throw error;
  }
  return (await response.json()) as ResumeExtraction;
}

export function getResumeExtraction(): Promise<ResumeExtraction> {
  return get<ResumeExtraction>("/api/resume/extraction");
}

export function deleteResumeExtraction(): Promise<{ removed: Record<string, number> }> {
  return fetch(`${API_BASE}/api/resume/extraction`, { method: "DELETE", credentials: "include" }).then(async (r) => {
    if (!r.ok) {
      let detail = `Request failed with status ${r.status}`;
      try {
        const parsed = await r.json();
        if (typeof parsed?.detail === "string") detail = parsed.detail;
      } catch {
        // keep the status-based message
      }
      throw new Error(detail);
    }
    return (await r.json()) as { removed: Record<string, number> };
  });
}

// Delete career profile (separate from Delete account): exact typed confirmation
// sent as a DELETE body. The backend enforces the confirmation server-side (422).
export function deleteCareerProfile(confirmation: string): Promise<{ deleted: Record<string, number> }> {
  return fetch(`${API_BASE}/api/profile/career`, {
    method: "DELETE",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify({ confirmation }),
  }).then(async (r) => {
    if (!r.ok) {
      let detail = `Request failed with status ${r.status}`;
      try {
        const parsed = await r.json();
        if (typeof parsed?.detail === "string") detail = parsed.detail;
      } catch {
        // keep the status-based message
      }
      throw new Error(detail);
    }
    return (await r.json()) as { deleted: Record<string, number> };
  });
}

// Delete account: the separate full-erasure action (DELETE /api/records/me).
export function deleteAccount(): Promise<{ deleted: Record<string, number> }> {
  return fetch(`${API_BASE}/api/records/me`, { method: "DELETE", credentials: "include" }).then(async (r) => {
    if (!r.ok) {
      let detail = `Request failed with status ${r.status}`;
      try {
        const parsed = await r.json();
        if (typeof parsed?.detail === "string") detail = parsed.detail;
      } catch {
        // keep the status-based message
      }
      throw new Error(detail);
    }
    return (await r.json()) as { deleted: Record<string, number> };
  });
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

// Task 17: adaptive two-mode diagnostic (server-owned versioned question bank,
// bounded answer-dependent selection, integrity affirmation, confirm-goal).

import type {
  DiagnosticMode,
  DiagnosticSessionDetail,
  DiagnosticSessionSummary,
  MarketContextInput,
} from "./diagnostic";

export function startDiagnosticSession(body: {
  mode: DiagnosticMode;
  target_role?: string;
  market_context?: MarketContextInput;
}): Promise<DiagnosticSessionDetail> {
  return post<typeof body, DiagnosticSessionDetail>("/api/diagnostic/sessions", body);
}

export function listDiagnosticSessions(): Promise<DiagnosticSessionSummary[]> {
  return get<DiagnosticSessionSummary[]>("/api/diagnostic/sessions");
}

export function getDiagnosticSession(id: number): Promise<DiagnosticSessionDetail> {
  return get<DiagnosticSessionDetail>(`/api/diagnostic/sessions/${id}`);
}

export function submitDiagnosticAnswer(
  id: number,
  body: { question_id: string; answer: string }
): Promise<DiagnosticSessionDetail> {
  return post<typeof body, DiagnosticSessionDetail>(`/api/diagnostic/sessions/${id}/answers`, body);
}

export function completeDiagnosticSession(id: number): Promise<DiagnosticSessionDetail> {
  return post<{ integrity_affirmed: true }, DiagnosticSessionDetail>(`/api/diagnostic/sessions/${id}/complete`, {
    integrity_affirmed: true,
  });
}

export function confirmDiagnosticGoal(id: number, path: string): Promise<DiagnosticSessionDetail> {
  return post<{ path: string; confirmed: true }, DiagnosticSessionDetail>(`/api/diagnostic/sessions/${id}/confirm-goal`, {
    path,
    confirmed: true,
  });
}

export function deleteDiagnosticSession(id: number): Promise<void> {
  return del(`/api/diagnostic/sessions/${id}`);
}

// Task 18: server-derived career map (pure read of persisted user-scoped data).

import type { CareerMap } from "./careerMap";

export function getCareerMap(): Promise<CareerMap> {
  return get<CareerMap>("/api/career-map");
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

export interface JobForYou {
  id: number;
  title: string;
  organization: string;
  kind: string;
  status: string;
  url: string;
  date: string;
  note: string;
  source_title: string | null;
  source_url: string | null;
  matched_skills: string[];
  matched_interests: string[];
  matched_companies: string[];
  score: number;
}

export interface JobSuggestion {
  rank: number;
  family: string;
  why: string[];
  evidence_gaps: string[];
  matched_skills: string[];
  skills_total: number;
  match_percent: number;
  session_id: number;
}

export interface JobsForYou {
  basis: {
    profile_reviewed: boolean;
    resume_on_file: boolean;
    resume_file_name: string | null;
    experience_level: string | null;
    skills: string[];
    target_roles: string[];
    target_companies: string[];
    goal: string | null;
  };
  jobs: JobForYou[];
  suggestions: JobSuggestion[];
  note: string;
  mock: boolean;
}

// Saved opportunities ordered server-side by the reviewed profile's own
// skills and target roles; the browser never re-derives the ranking.
export function getJobsForYou(): Promise<JobsForYou> {
  return get<JobsForYou>("/api/jobs/for-you");
}

export interface DiscoveredJob {
  title: string;
  url: string;
  snippet: string;
  query: string;
  organization: string;
  published_date: string;
  apply_kind: "email" | "company_career_page" | "job_board" | "posting_page";
  apply_url: string;
  apply_label: string;
  source_host: string;
  source_kind: "official" | "job_board" | "web";
  matched_skills: string[];
  missing_skills: string[];
  skills_mentioned: number;
  match_percent: number;
}

export interface JobDiscovery {
  jobs: DiscoveredJob[];
  queries: string[];
  provider: string;
  fetched_at: string;
  note: string;
}

// Live web job search: the backend searches with its provider key and ranks
// real postings against the reviewed profile. No key configured -> 503.
export function discoverJobs(role?: string): Promise<JobDiscovery> {
  return post<{ role?: string }, JobDiscovery>("/api/jobs/discover", { role });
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

// Task 12: live roadmap suggestions (typed, source-grounded server-side).

export function suggestRoadmap(request: RoadmapSuggestRequest): Promise<RoadmapSuggestResponse> {
  return post<RoadmapSuggestRequest, RoadmapSuggestResponse>("/api/roadmap/suggest", request);
}

export function icsDownloadUrl(icsUrl: string): string {
  return `${API_BASE}${icsUrl}`;
}

// Task 19: reviewed development actions (local fixture catalog + the user's own
// engagement records). Filters are sent as query parameters; the server rejects
// a value the catalog does not hold instead of returning an empty list.

import type {
  DevelopmentActionCatalog,
  DevelopmentActionItem,
  DevelopmentActionFilters,
  EngagedAction,
} from "./developmentActions";

export type DevelopmentActionQuery = Partial<Omit<DevelopmentActionFilters, "action_type">> & {
  action_type?: string;
};

export function listDevelopmentActions(
  filters: DevelopmentActionQuery = {}
): Promise<DevelopmentActionCatalog> {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(filters)) {
    if (value === null || value === undefined || value === "") continue;
    params.set(key, String(value));
  }
  const query = params.toString();
  return get<DevelopmentActionCatalog>(`/api/development/actions${query ? `?${query}` : ""}`);
}

export function listEngagedActions(): Promise<{ actions: EngagedAction[]; mock: boolean }> {
  return get<{ actions: EngagedAction[]; mock: boolean }>("/api/development/actions/engaged");
}

export function saveActionEngagement(
  actionId: string,
  body: { state: string; note?: string }
): Promise<DevelopmentActionItem> {
  return put<{ state: string; note?: string }, DevelopmentActionItem>(
    `/api/development/actions/${actionId}/engagement`,
    body
  );
}

export function clearActionEngagement(actionId: string): Promise<void> {
  return del(`/api/development/actions/${actionId}/engagement`);
}

// Task 20: unified activity feed (derived server-side) plus dismissal of a
// derived profile-update suggestion. There is no endpoint that applies a
// suggestion to the profile: the user edits their profile themselves.

import type { ActivityFeed } from "./activity";

export function getActivity(): Promise<ActivityFeed> {
  return get<ActivityFeed>("/api/activity");
}

export function dismissProfileSuggestion(
  suggestionId: string
): Promise<{ suggestion_id: string; created_at: string }> {
  return post<Record<string, never>, { suggestion_id: string; created_at: string }>(
    `/api/activity/suggestions/${encodeURIComponent(suggestionId)}/dismiss`,
    {}
  );
}

export function restoreProfileSuggestion(suggestionId: string): Promise<void> {
  return del(`/api/activity/suggestions/${encodeURIComponent(suggestionId)}/dismiss`);
}

// Task 21: contextual assistant. The request carries the conversation only; the
// server assembles the trusted context and reports which sources it used.

import type { AssistantChatResponse, AssistantContext } from "./assistant";
import type { ChatMessage } from "./types";

export function getAssistantContext(): Promise<AssistantContext> {
  return get<AssistantContext>("/api/assistant/context");
}

export function assistantChat(body: { messages: ChatMessage[] }): Promise<AssistantChatResponse> {
  return post<{ messages: ChatMessage[] }, AssistantChatResponse>("/api/assistant/chat", body);
}

// Task 23: authenticated calendar workspace read (month grid, agenda, learning
// plans, completion history). Derived server-side from recorded dates only.

import type { CalendarWorkspace } from "./calendarWorkspace";

export function getCalendarWorkspace(month?: string): Promise<CalendarWorkspace> {
  const suffix = month ? `?month=${encodeURIComponent(month)}` : "";
  return get<CalendarWorkspace>(`/api/calendar/workspace${suffix}`);
}
