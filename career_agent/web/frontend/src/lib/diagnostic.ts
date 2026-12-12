// Task 17: adaptive diagnostic types. The server owns the versioned question
// bank/rubric, the bounded answer-dependent selection, and all scoring; the
// browser only renders what the typed API returns and never labels mock output
// as live (every response carries `mock`).

export type DiagnosticMode = "career_discovery" | "goal_diagnostic";
export type AnswerMode = "text" | "code";
export type DimensionLevel = "evidenced" | "partially_evidenced" | "not_evidenced";

export interface MarketContextInput {
  source: string;
  as_of: string;
}

export interface DiagnosticQuestion {
  question_id: string;
  ord: number;
  prompt: string;
  answer_mode: AnswerMode;
  dimension: string;
}

export interface DiagnosticSessionSummary {
  id: number;
  mode: DiagnosticMode;
  target_role: string | null;
  question_set_version: number;
  rubric_version: number;
  status: "in_progress" | "completed";
  integrity_affirmed: boolean;
  confirmed_goal: string | null;
  started_at: string;
  completed_at: string | null;
  mock: boolean;
}

export interface DimensionFeedback {
  key: string;
  label: string;
  level: DimensionLevel;
  rule: string;
  evidence: string[];
}

export interface CareerPathSuggestion {
  rank: number;
  id: string;
  family: string;
  why: string[];
  evidence_gaps: string[];
}

export interface MarketNote {
  available: boolean;
  source?: string;
  as_of?: string;
  note: string;
}

export interface DiagnosticResult {
  mode: DiagnosticMode;
  target_role: string | null;
  question_set_version: number;
  rubric_version: number;
  questions_answered: number;
  dimensions: DimensionFeedback[];
  career_paths: CareerPathSuggestion[] | null;
  market: MarketNote;
  disclaimer: string;
  mock: boolean;
}

export interface DiagnosticSessionDetail extends DiagnosticSessionSummary {
  questions: DiagnosticQuestion[];
  answers: Record<string, string>;
  answered_count: number;
  next_question: DiagnosticQuestion | null;
  can_complete: boolean;
  result: DiagnosticResult | null;
}

export const DIMENSION_LEVEL_LABELS: Record<DimensionLevel, string> = {
  evidenced: "Evidenced in your answers",
  partially_evidenced: "Partially evidenced",
  not_evidenced: "Not evidenced yet",
};
