import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import DashboardPage from "@/app/(workspace)/dashboard/page";

vi.mock("next/link", () => ({
  default: ({ href, children, ...props }: { href: string; children: React.ReactNode }) => (
    <a href={href} {...props}>
      {children}
    </a>
  ),
}));

const FULL_MAP = {
  profile_reviewed: true,
  reviewed_at: "2026-12-08T10:00:00Z",
  profile_summary: {
    full_name: "Ada Lovelace",
    location: "Bengaluru",
    experience_level: "fresher",
    work_mode: "Hybrid",
    skills: ["Python", "SQL"],
    target_roles: ["Backend Engineer"],
    target_companies: [],
  },
  goal: { value: "Software Engineering", source: "confirmed_diagnostic" },
  stages: [
    { key: "profile", label: "Profile", description: "Reviewed profile on record", done: true, current: false },
    { key: "goal", label: "Goal", description: "Confirmed or saved career goal", done: true, current: false },
    { key: "diagnostic", label: "Diagnostic", description: "Completed adaptive diagnostic", done: true, current: false },
    { key: "plan", label: "Plan", description: "Roadmap actions on record", done: true, current: false },
    { key: "activity", label: "Activity", description: "Applications, events, triage, drafts", done: false, current: true },
  ],
  current_stage: "activity",
  diagnostics: [
    {
      id: 3,
      mode: "career_discovery",
      status: "completed",
      target_role: null,
      started_at: "2026-12-08T10:00:00Z",
      completed_at: "2026-12-08T10:30:00Z",
      confirmed_goal: "Software Engineering",
      dimensions: [{ key: "interests", label: "Interests", level: "evidenced" }],
      career_paths: [],
    },
  ],
  gaps: [
    {
      id: "session-3-planning",
      session_id: 3,
      mode: "career_discovery",
      dimension_key: "planning",
      label: "Planning",
      level: "not_evidenced",
      note: 'Diagnostic session #3 recorded no fully detailed answer for "Planning".',
    },
  ],
  actions: [
    {
      id: 1,
      title: "Finish DSA set",
      done: 0 as unknown as boolean,
      completed_at: null,
      created_at: "2026-12-08T11:00:00Z",
      source_title: "DSA practice",
      source_url: "https://example.com/dsa",
    },
  ],
  progress: {
    roadmap_done: 0,
    roadmap_total: 1,
    diagnostics_completed: 1,
    diagnostics_total: 1,
    applications_total: 1,
    applications_by_status: { applied: 1 },
    events_total: 1,
    open_opportunities: 1,
    note: "Checklist and activity counts only — not a readiness score, hiring likelihood, job guarantee, or measure of real skill.",
  },
  recommendations: [
    {
      kind: "career_path",
      session_id: 3,
      rank: 1,
      id: "software-engineering",
      family: "Software Engineering",
      why: ['reviewed profile skill "Python" matches this family on: python.'],
      evidence_gaps: [],
      confirmed: true,
    },
  ],
  activity: {
    applications: [{ id: 1, title: "SWE role", organization: "Acme", status: "applied", date: "", url: "" }],
    events: [{ id: 1, title: "Info session", start: "2026-12-12T17:00:00", source_title: "Acme jobs page", source_url: "https://acme.example/jobs" }],
    opportunities_open: [
      { id: 2, title: "SWE role", organization: "Acme", kind: "job", source_title: "Acme jobs page", source_url: "https://acme.example/jobs" },
    ],
    mail_triage_total: 0,
    social_drafts_total: 0,
  },
  next_action: { label: "Complete roadmap action: Finish DSA set", href: "/roadmap", reason: "The first incomplete roadmap action is the next step." },
  empty: { profile: false, goal: false, diagnostic: false, roadmap: false, activity: false },
  mock: true,
};

const EMPTY_MAP = {
  ...FULL_MAP,
  profile_reviewed: false,
  reviewed_at: null,
  goal: null,
  stages: FULL_MAP.stages.map((s) => ({ ...s, done: false, current: s.key === "profile" })),
  current_stage: "profile",
  diagnostics: [],
  gaps: [],
  actions: [],
  progress: { ...FULL_MAP.progress, roadmap_done: 0, roadmap_total: 0, diagnostics_completed: 0, diagnostics_total: 0, applications_total: 0, applications_by_status: {}, events_total: 0, open_opportunities: 0 },
  recommendations: [],
  activity: { applications: [], events: [], opportunities_open: [], mail_triage_total: 0, social_drafts_total: 0 },
  next_action: { label: "Review your profile in setup", href: "/onboarding", reason: "A reviewed profile is required before everything else." },
  empty: { profile: true, goal: true, diagnostic: true, roadmap: true, activity: true },
};

function stubFetch(map: unknown = FULL_MAP, fail = false) {
  vi.stubGlobal(
    "fetch",
    vi.fn((url: unknown) => {
      const u = String(url);
      if (u.includes("/api/career-map")) {
        if (fail) return Promise.resolve({ ok: false, status: 500, json: () => Promise.resolve({ detail: "session expired" }) } as Response);
        return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(map) } as Response);
      }
      return Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve({ detail: "not found" }) } as Response);
    })
  );
}

describe("Career Map workspace (Task 18)", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("shows loading, then the stage map with current stage, goal source, next action, and attributed evidence", async () => {
    stubFetch();
    render(<DashboardPage />);
    expect(screen.getByRole("status")).toHaveTextContent(/loading/i);

    // five stages render as a map with the current one marked
    const stagesRegion = await screen.findByRole("list", { name: "Career map stages" });
    expect(stagesRegion).toHaveTextContent("1. Profile");
    // the reviewed timestamp renders as a short date, never the raw ISO string
    expect(stagesRegion).toHaveTextContent("Reviewed 8 Dec 2026");
    expect(stagesRegion).not.toHaveTextContent("2026-12-08T10:00:00Z");
    expect(stagesRegion).toHaveTextContent("5. Activity");
    expect(screen.getByLabelText("Stage 5: Activity (current)")).toBeInTheDocument();
    expect(screen.getAllByText("Current").length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("On record").length).toBe(4);

    // confirmed goal with its recorded source
    expect(screen.getAllByText("Software Engineering").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText(/Confirmed by you in a career-discovery diagnostic/i)).toBeInTheDocument();

    // one deterministic next action with its reason — and it is the page's
    // main priority: the hero sits before the stage map in the document
    expect(screen.getByText("Do this next")).toBeInTheDocument();
    expect(screen.getByText("Complete roadmap action: Finish DSA set")).toBeInTheDocument();
    expect(screen.getByText(/first incomplete roadmap action/i)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Open" })).toHaveAttribute("href", "/roadmap");
    const hero = screen.getByLabelText("Next action");
    const stages = screen.getByRole("list", { name: "Career map stages" });
    expect(hero.compareDocumentPosition(stages) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();

    // gap attributed to its diagnostic session
    expect(screen.getByText("Planning")).toBeInTheDocument();
    expect(screen.getAllByText(/session #3/).length).toBeGreaterThanOrEqual(1);

    // action with persisted provenance
    expect(screen.getByText("Actions from your roadmap")).toBeInTheDocument();
    expect(screen.getByText("Finish DSA set")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "DSA practice" })).toHaveAttribute("href", "https://example.com/dsa");

    // transparent progress with the honest disclaimer
    expect(screen.getByText("Progress (transparent counts)")).toBeInTheDocument();
    expect(screen.getByText("Roadmap actions completed: 0 of 1")).toBeInTheDocument();
    expect(screen.getByText(/not a readiness score/i)).toBeInTheDocument();

    // grounded recommendation attributed to the session, marked confirmed
    expect(screen.getByText("1. Software Engineering")).toBeInTheDocument();
    expect(screen.getByText(/from diagnostic session #3/i)).toBeInTheDocument(); // recommendation attribution
    expect(screen.getByText("Confirmed goal")).toBeInTheDocument();

    // activity rail shows only persisted records
    expect(screen.getAllByText("SWE role").length).toBeGreaterThanOrEqual(1); // application + opportunity
    expect(screen.getByText("applied")).toBeInTheDocument();
    expect(screen.getByText("Info session")).toBeInTheDocument();
  });

  it("switches to the accessible outline view via an aria-pressed toggle", async () => {
    stubFetch();
    render(<DashboardPage />);
    await screen.findByRole("list", { name: "Career map stages" });
    const outlineToggle = screen.getByRole("button", { name: /outline/i });
    expect(outlineToggle).toHaveAttribute("aria-pressed", "false");
    await userEvent.click(outlineToggle);
    expect(outlineToggle).toHaveAttribute("aria-pressed", "true");
    const outline = await screen.findByRole("list", { name: "Career map outline" });
    expect(outline).toHaveTextContent("1. Profile");
    expect(outline).toHaveTextContent("5. Activity");
    // map view is replaced
    expect(screen.queryByRole("list", { name: "Career map stages" })).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /^map$/i }));
    expect(await screen.findByRole("list", { name: "Career map stages" })).toBeInTheDocument();
  });

  it("shows calm empty states leading to the right workflows when nothing is saved", async () => {
    stubFetch(EMPTY_MAP);
    render(<DashboardPage />);
    expect(await screen.findByText(/Your career map is empty/i)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /start with your profile/i })).toHaveAttribute("href", "/onboarding");
    expect(screen.getByText(/No goal on record yet/i)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /set a target or run career discovery/i })).toHaveAttribute("href", "/targets");
    expect(screen.getByText("Review your profile in setup")).toBeInTheDocument();
    expect(screen.getByText(/No roadmap actions saved yet/i)).toBeInTheDocument();
    expect(screen.getByText(/No applications, events, or saved opportunities yet/i)).toBeInTheDocument();
    expect(screen.getByText(/No recommendations yet/i)).toBeInTheDocument();
  });

  it("shows an accessible error state when the map fails to load", async () => {
    stubFetch(FULL_MAP, true);
    render(<DashboardPage />);
    expect(await screen.findByRole("alert")).toHaveTextContent("session expired");
  });
});
