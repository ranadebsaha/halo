// Task 21: the contextual assistant. The browser sends the conversation only;
// the server assembles the trusted context from the user's persisted career map
// and reports which sources it used, so the rail can disclose exactly that.
// Durable cross-session memory does not exist yet: closing the page clears the
// conversation.

export interface AssistantContext {
  text: string;
  sources: string[];
  chars: number;
  max_chars: number;
  truncated: boolean;
  available: boolean;
  note: string;
}

export interface AssistantChatResponse {
  reply: string;
  context: {
    sources: string[];
    chars: number;
    truncated: boolean;
    available: boolean;
  };
  mock: boolean;
}

const CONTEXT_SOURCE_LABELS: Record<string, string> = {
  reviewed_profile: "Reviewed profile",
  goal: "Career goal",
  diagnostic: "Latest diagnostic evidence",
  gaps: "Recorded evidence gaps",
  next_action: "Next recorded action",
  progress: "Tracked progress",
};

// A source the labels do not know still renders honestly instead of vanishing.
export function contextSourceLabel(source: string): string {
  return CONTEXT_SOURCE_LABELS[source] ?? `${source.replace(/_/g, " ")} (custom context source)`;
}

export const ASSISTANT_MEMORY_NOTE =
  "This conversation lives on this page only. It is not saved and does not carry over to another page or session.";
