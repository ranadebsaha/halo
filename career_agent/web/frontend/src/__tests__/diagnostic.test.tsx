import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import ResumeDiagnosticPage from "@/app/(workspace)/resume/page";

vi.mock("next/link", () => ({
  default: ({ href, children, ...props }: { href: string; children: React.ReactNode }) => (
    <a href={href} {...props}>
      {children}
    </a>
  ),
}));

const ROLES = [{ id: 1, kind: "role", value: "Backend Engineer", created_at: "now" }];

const REVIEWED_PROFILE = {
  full_name: "Ada Lovelace",
  headline: null,
  location: "Bengaluru",
  goal: "Become a backend engineer",
  work_mode: "Hybrid",
  experience_level: "fresher",
  preparation_focus: null,
  target_roles: ["Backend Engineer"],
  target_companies: [],
  preferred_locations: [],
  education: [],
  experience: [],
  skills: [{ value: "Python" }],
  projects: [],
  certifications: [],
  achievements: [],
  links: [],
  reviewed_at: "2026-12-08T10:00:00Z",
  resume: null,
};

const QUESTIONS = [
  { question_id: "q_cd_1", ord: 1, prompt: "Which tasks have you enjoyed most?", answer_mode: "text", dimension: "interests" },
  { question_id: "q_cd_2", ord: 2, prompt: "What do people ask your help with?", answer_mode: "text", dimension: "strengths_evidence" },
  { question_id: "q_cd_3", ord: 3, prompt: "Describe one project end-to-end.", answer_mode: "text", dimension: "experience_evidence" },
  { question_id: "q_cd_4", ord: 4, prompt: "Which constraints matter to you?", answer_mode: "text", dimension: "constraints_preferences" },
  { question_id: "q_cd_5", ord: 5, prompt: "Paste a piece of code you are proud of.", answer_mode: "code", dimension: "technical_affinity" },
];

const RESULT = {
  mode: "career_discovery",
  target_role: null,
  question_set_version: 1,
  rubric_version: 1,
  questions_answered: 5,
  dimensions: [
    {
      key: "interests",
      label: "Interests",
      level: "evidenced",
      rule: "evidenced = at least one recorded answer for this dimension with at least 120 characters; partially_evidenced = answered but shorter; not_evidenced = no recorded answer for this dimension.",
      evidence: ['Recorded answer to "Which tasks have you enjoyed most?": "I enjoy writing code…"'],
    },
  ],
  career_paths: [
    {
      rank: 1,
      id: "software-engineering",
      family: "Software Engineering",
      why: ["reviewed profile skill \"Python\" matches this family on: python."],
      evidence_gaps: ["No recorded answer yet fully covers the \"Planning\" dimension."],
    },
  ],
  market: { available: false, note: "Current market data is unavailable: no fresh, verified source was supplied with this session." },
  disclaimer: "Dimension feedback reflects only your recorded answers and reviewed profile evidence. It is not an aptitude test, a hiring probability, a job guarantee, or an identity verification.",
  mock: true,
};

interface StubState {
  reviewed: boolean;
  targets: unknown[];
  sessions: unknown[];
  attempts: unknown[];
  failStart?: boolean;
}

function makeSessionDetail(state: StubState, id: number) {
  const answered = (state as { answered?: Record<number, string[]> }).answered?.[id] ?? [];
  const next = QUESTIONS.find((q) => !answered.includes(q.question_id)) ?? null;
  return {
    id,
    mode: "career_discovery",
    target_role: null,
    question_set_version: 1,
    rubric_version: 1,
    status: "in_progress",
    integrity_affirmed: false,
    confirmed_goal: null,
    started_at: "2026-12-08T10:00:00Z",
    completed_at: null,
    mock: true,
    questions: QUESTIONS,
    answers: Object.fromEntries(answered.map((qid) => [qid, "A detailed answer that is long enough to count as detailed evidence for the rubric."])),
    answered_count: answered.length,
    next_question: next,
    can_complete: answered.length >= 5,
    result: null,
  };
}

function stubFetch(state: StubState & { answered?: Record<number, string[]> }) {
  return vi.fn((url: unknown, init?: RequestInit) => {
    const u = String(url);
    const method = init?.method ?? "GET";
    const json = (body: unknown, ok = true, status = 200) =>
      Promise.resolve({ ok, status, json: () => Promise.resolve(body) } as Response);
    if (u.includes("/api/profile") && method === "GET") return json(state.reviewed ? REVIEWED_PROFILE : { ...REVIEWED_PROFILE, reviewed_at: null });
    if (u.includes("/api/records/targets")) return json(state.targets);
    if (u.includes("/api/records/diagnostic-attempts")) return json(state.attempts);
    if (u.endsWith("/api/diagnostic/sessions") && method === "GET") return json(state.sessions);
    if (u.endsWith("/api/diagnostic/sessions") && method === "POST") {
      if (state.failStart) return json({ detail: "start failed" }, false, 500);
      const id = 1;
      state.answered = { ...state.answered, [id]: [] };
      const rec = { id, mode: "career_discovery", target_role: null, question_set_version: 1, rubric_version: 1, status: "in_progress", integrity_affirmed: false, confirmed_goal: null, started_at: "2026-12-08T10:00:00Z", completed_at: null, mock: true };
      state.sessions.push(rec);
      return json(makeSessionDetail(state, id), true, 201);
    }
    const answerMatch = u.match(/\/api\/diagnostic\/sessions\/(\d+)\/answers/);
    if (answerMatch && method === "POST") {
      const id = Number(answerMatch[1]);
      const body = JSON.parse(String(init?.body)) as { question_id: string; answer: string };
      state.answered![id] = [...(state.answered![id] ?? []), body.question_id];
      return json(makeSessionDetail(state, id));
    }
    const completeMatch = u.match(/\/api\/diagnostic\/sessions\/(\d+)\/complete/);
    if (completeMatch && method === "POST") {
      const id = Number(completeMatch[1]);
      const detail = { ...makeSessionDetail(state, id), status: "completed", integrity_affirmed: true, completed_at: "2026-12-08T11:00:00Z", result: RESULT };
      return json(detail);
    }
    const confirmMatch = u.match(/\/api\/diagnostic\/sessions\/(\d+)\/confirm-goal/);
    if (confirmMatch && method === "POST") {
      const id = Number(confirmMatch[1]);
      const body = JSON.parse(String(init?.body)) as { path: string; confirmed: boolean };
      const detail = { ...makeSessionDetail(state, id), status: "completed", integrity_affirmed: true, completed_at: "2026-12-08T11:00:00Z", result: RESULT, confirmed_goal: body.path };
      return json(detail);
    }
    const deleteMatch = u.match(/\/api\/diagnostic\/sessions\/(\d+)$/);
    if (deleteMatch && method === "DELETE") {
      state.sessions = state.sessions.filter((s) => (s as { id: number }).id !== Number(deleteMatch[1]));
      return json(null, true, 204);
    }
    return json({ detail: "not found" }, false, 404);
  });
}

function fillCurrentAnswer() {
  fireEvent.change(screen.getByLabelText(/Answer for question \d+/), {
    target: { value: "A detailed scenario answer that is comfortably longer than one hundred twenty characters in total." },
  });
}

describe("Adaptive Diagnostic page (Task 17)", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("requires a reviewed profile before either mode and links to setup", async () => {
    vi.stubGlobal("fetch", stubFetch({ reviewed: false, targets: ROLES, sessions: [], attempts: [] }));
    render(<ResumeDiagnosticPage />);
    expect(await screen.findByText(/Review your profile first/i)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /go to profile setup/i })).toHaveAttribute("href", "/onboarding");
    expect(screen.queryByText(/Start a diagnostic/i)).not.toBeInTheDocument();
  });

  it("goal_diagnostic without saved roles links to the Target Workspace", async () => {
    vi.stubGlobal("fetch", stubFetch({ reviewed: true, targets: [], sessions: [], attempts: [] }));
    render(<ResumeDiagnosticPage />);
    await userEvent.click(await screen.findByLabelText(/I already have a target role/i));
    expect(await screen.findByText(/Target Workspace/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /start diagnostic/i })).toBeDisabled();
  });

  it("runs the full adaptive flow: questions, integrity affirmation, feedback, ranked paths, confirm goal", async () => {
    const state: StubState & { answered?: Record<number, string[]> } = { reviewed: true, targets: ROLES, sessions: [], attempts: [], answered: {} };
    const fetchMock = stubFetch(state);
    vi.stubGlobal("fetch", fetchMock);
    render(<ResumeDiagnosticPage />);

    await userEvent.click(await screen.findByLabelText(/Help me choose a career goal/i));
    await userEvent.click(screen.getByRole("button", { name: /start diagnostic/i }));

    // answer all 5 questions one at a time
    for (let i = 1; i <= 5; i++) {
      expect(await screen.findByText(QUESTIONS[i - 1].prompt)).toBeInTheDocument();
      fillCurrentAnswer();
      await userEvent.click(screen.getByRole("button", { name: /save answer & continue/i }));
    }

    // completion requires the integrity affirmation
    const completeButton = await screen.findByRole("button", { name: /complete diagnostic/i });
    expect(completeButton).toBeDisabled();
    await userEvent.click(screen.getByRole("checkbox"));
    expect(completeButton).toBeEnabled();
    await userEvent.click(completeButton);

    // transparent dimension feedback with the honest disclaimer
    expect(await screen.findByRole("heading", { name: /dimension feedback/i })).toBeInTheDocument();
    expect(screen.getByText(/not an aptitude test/i)).toBeInTheDocument();
    expect(screen.getByText(/Evidenced in your answers/i)).toBeInTheDocument();
    expect(screen.getByText(/Current market data is unavailable/i)).toBeInTheDocument();

    // ranked career paths with evidence, then explicit two-step confirmation
    expect(screen.getByText(/Ranked career paths/i)).toBeInTheDocument();
    expect(screen.getByText(/1\. Software Engineering/)).toBeInTheDocument();
    const setGoal = screen.getByRole("button", { name: /Set "Software Engineering" as my active goal/i });
    await userEvent.click(setGoal);
    await userEvent.click(screen.getByRole("button", { name: /Confirm: set "Software Engineering" as my active goal/i }));
    expect(await screen.findByText(/now saved as your active goal/i)).toBeInTheDocument();
    expect(screen.getByText("Active goal")).toBeInTheDocument();
    // the story continues from here without going back through the workspace
    const nextSteps = screen.getByLabelText("Next steps after your goal");
    expect(nextSteps).toHaveTextContent("Goal saved. Do this next");
    expect(screen.getByRole("link", { name: "See matched jobs" })).toHaveAttribute("href", "/jobs");
    expect(screen.getByRole("link", { name: "Build your preparation plan" })).toHaveAttribute("href", "/actions");

    const confirmCall = fetchMock.mock.calls.find(
      ([u, init]) => String(u).includes("/confirm-goal") && (init as RequestInit)?.method === "POST"
    );
    expect(confirmCall?.[1]).toMatchObject({ credentials: "include" });
    expect(JSON.parse(String((confirmCall?.[1] as RequestInit).body))).toEqual({ path: "Software Engineering", confirmed: true });
  });

  it("arriving with a pre-chosen discovery path starts it without asking again", async () => {
    window.history.replaceState(null, "", "/resume?mode=career_discovery&autostart=1");
    try {
      const state: StubState & { answered?: Record<number, string[]> } = { reviewed: true, targets: ROLES, sessions: [], attempts: [], answered: {} };
      const fetchMock = stubFetch(state);
      vi.stubGlobal("fetch", fetchMock);
      render(<ResumeDiagnosticPage />);
      // the first question arrives directly: no "What do you need?" second asking
      expect(await screen.findByText(QUESTIONS[0].prompt)).toBeInTheDocument();
      expect(screen.queryByText(/What do you need\?/i)).not.toBeInTheDocument();
      const startCall = fetchMock.mock.calls.find(
        ([u, init]) => String(u).endsWith("/api/diagnostic/sessions") && (init as RequestInit)?.method === "POST"
      );
      expect(startCall).toBeDefined();
      expect(JSON.parse(String((startCall?.[1] as RequestInit).body))).toMatchObject({ mode: "career_discovery" });
    } finally {
      window.history.replaceState(null, "", "/");
    }
  });

  it("shows an accessible error when starting fails", async () => {
    vi.stubGlobal("fetch", stubFetch({ reviewed: true, targets: ROLES, sessions: [], attempts: [], failStart: true }));
    render(<ResumeDiagnosticPage />);
    await userEvent.click(await screen.findByLabelText(/Help me choose a career goal/i));
    await userEvent.click(screen.getByRole("button", { name: /start diagnostic/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent("start failed");
  });

  it("lists prior diagnostic sessions with an honest empty state", async () => {
    vi.stubGlobal("fetch", stubFetch({ reviewed: true, targets: ROLES, sessions: [], attempts: [] }));
    render(<ResumeDiagnosticPage />);
    expect(await screen.findByText(/No diagnostic sessions yet/i)).toBeInTheDocument();

    const state: StubState & { answered?: Record<number, string[]> } = {
      reviewed: true,
      targets: ROLES,
      sessions: [{ id: 7, mode: "goal_diagnostic", target_role: "Backend Engineer", question_set_version: 1, rubric_version: 1, status: "completed", integrity_affirmed: true, confirmed_goal: null, started_at: "2026-12-08T09:00:00Z", completed_at: "2026-12-08T09:30:00Z", mock: true }],
      attempts: [],
      answered: {},
    };
    vi.stubGlobal("fetch", stubFetch(state));
    render(<ResumeDiagnosticPage />);
    await waitFor(() => expect(screen.getAllByText(/Goal: Backend Engineer/i).length).toBeGreaterThanOrEqual(1));
    expect(screen.getByText("completed")).toBeInTheDocument();
  });
});
