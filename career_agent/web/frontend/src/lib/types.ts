export type Task =
  | "career-guidance"
  | "resume-diagnostic"
  | "job-match"
  | "calendar"
  | "email-triage"
  | "social-drafts";

export type MailStatus =
  | "Applied"
  | "Shortlisted"
  | "Coding Test"
  | "Interview Scheduled"
  | "Selected/Offer/Winner"
  | "Rejected";

export interface HealthResponse {
  status: "ok";
  mock: boolean;
}

export interface ChatMessage {
  role: "system" | "user" | "assistant";
  content: string;
}

export interface ChatRequest {
  task: Task;
  messages: ChatMessage[];
  source_context: string;
}

export interface ChatResponse {
  task: Task;
  reply: string;
  mock: boolean;
}

export interface ResumeDiagnoseRequest {
  resume_text: string;
  target_role: string;
  source_context: string;
}

export interface ResumeDiagnoseResponse {
  questions: string[];
  mock: boolean;
}

export interface SkillGap {
  skill: string;
  evidence: string;
}

export interface JobMatchRequest {
  resume_text: string;
  target_role: string;
  job_descriptions: string[];
  source_context: string;
}

export interface JobMatchResponse {
  gaps: SkillGap[];
  resources: string[];
  mock: boolean;
}

export interface CalendarEvent {
  title: string;
  start: string;
  end: string;
  location: string;
  reminder_minutes: number;
  url: string;
  notes: string;
}

export interface CalendarRequest {
  event: CalendarEvent;
  source_context: string;
}

export interface CalendarResponse {
  event: CalendarEvent;
  ics_url: string;
  mock: boolean;
}

export interface MailTriageRequest {
  message: string;
  source_context: string;
}

export interface MailTriageResponse {
  status: MailStatus;
  evidence: string[];
  checklist_48h: string[] | null;
  mock: boolean;
}

export interface PostsDraftRequest {
  status: "Selected/Offer/Winner";
  details: string;
  source_context: string;
}

export interface PostsDraftResponse {
  linkedin: string;
  x: string;
  mock: boolean;
}
