import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import DashboardPage from "@/app/(workspace)/dashboard/page";

vi.mock("next/link", () => ({
  default: ({ href, children, ...props }: { href: string; children: React.ReactNode }) => (
    <a href={href} {...props}>
      {children}
    </a>
  ),
}));

const PROFILE = {
  user_id: 1,
  headline: null,
  location: "Berlin",
  goal: "Backend engineer at a startup",
  work_mode: "Hybrid",
  preparation_focus: "DSA",
};

function stubFetch(overrides: Record<string, unknown> = {}) {
  const data = {
    "/api/records/profile": PROFILE,
    "/api/records/targets": [
      { id: 1, kind: "role", value: "Backend Engineer", created_at: "now" },
      { id: 2, kind: "company", value: "Acme", created_at: "now" },
    ],
    "/api/records/onboarding": {
      user_id: 1,
      answers: { target_role: "Backend Engineer", work_mode: "Hybrid", preparation_focus: "DSA" },
    },
    "/api/records/diagnostic-attempts": [],
    "/api/records/roadmap": [
      { id: 1, title: "Finish DSA set", source_url: "https://example.invalid/dsa", done: 1, created_at: "now", completed_at: "now" },
      { id: 2, title: "Build portfolio", source_url: "", done: 0, created_at: "now", completed_at: null },
    ],
    "/api/records/opportunities": [
      {
        id: 1,
        title: "SWE role",
        organization: "Acme",
        kind: "job",
        status: "open",
        url: "https://acme.example/jobs/swe",
        date: "2026-12-20",
        note: "",
        source_id: 5,
        source_title: "Acme jobs page",
        source_url: "https://acme.example/jobs",
      },
      {
        id: 2,
        title: "Old role",
        organization: "OldCo",
        kind: "job",
        status: "closed",
        url: "",
        date: "",
        note: "",
        source_id: null,
        source_title: null,
        source_url: null,
      },
    ],
    "/api/records/events": [
      {
        id: 1,
        title: "Info session",
        start: "2026-12-12T17:00:00",
        end: "2026-12-12T18:00:00",
        location: "Online",
        url: "https://acme.example/info",
        reminder_minutes: 1440,
        source_id: 5,
        source_title: "Acme jobs page",
        source_url: "https://acme.example/jobs",
      },
    ],
    ...overrides,
  };

  vi.stubGlobal(
    "fetch",
    vi.fn((url: unknown) => {
      const u = String(url);
      for (const [path, body] of Object.entries(data)) {
        if (u.includes(path)) {
          if (body instanceof Error) return Promise.resolve({ ok: false, status: 500, json: () => Promise.resolve({ detail: body.message }) });
          return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(body) });
        }
      }
      return Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve({ detail: "not found" }) });
    })
  );
}

describe("DashboardPage (Task 7 overview)", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("shows loading, then overview counts, next action, and provenance-labelled rail cards", async () => {
    stubFetch();
    render(<DashboardPage />);
    expect(screen.getByRole("status")).toHaveTextContent(/loading/i);

    // overview counts (no score anywhere)
    expect(await screen.findByText("Backend engineer at a startup")).toBeInTheDocument();
    const overview = screen.getByRole("region", { name: "Overview" });
    expect(overview).toHaveTextContent("2"); // targets
    expect(overview).toHaveTextContent("1/2"); // roadmap progress
    expect(overview).toHaveTextContent("Work mode: Hybrid");

    // targets + intention + onboarding complete and no diagnostic yet -> diagnostic is next
    // (an incomplete roadmap item must NOT outrank it before the diagnostic flow exists)
    const nextAction = screen.getByText(/Start the resume diagnostic/i);
    expect(nextAction).toBeInTheDocument();
    expect(screen.queryByText(/Complete roadmap item/i)).not.toBeInTheDocument();

    // right rail: open opportunity with external link + provenance; closed one hidden
    const rail = screen.getByRole("complementary", { name: "Opportunities and events" });
    expect(rail).toHaveTextContent("SWE role");
    expect(rail).toHaveTextContent("Acme");
    expect(rail).not.toHaveTextContent("Old role");
    const oppLink = screen.getByRole("link", { name: "Opportunity link" });
    expect(oppLink).toHaveAttribute("href", "https://acme.example/jobs/swe");
    const sourceLinks = screen.getAllByRole("link", { name: "Acme jobs page" });
    expect(sourceLinks).toHaveLength(2); // opportunity + event provenance
    expect(sourceLinks[0]).toHaveAttribute("href", "https://acme.example/jobs");
    expect(rail).toHaveTextContent("Info session");
    expect(rail).toHaveTextContent("Online");
  });

  it("shows empty states when nothing is saved; next action is Target Workspace (priority a)", async () => {
    stubFetch({
      "/api/records/profile": { ...PROFILE, goal: null, work_mode: null },
      "/api/records/targets": [],
      "/api/records/onboarding": { user_id: 1, answers: {} },
      "/api/records/diagnostic-attempts": [],
      "/api/records/roadmap": [],
      "/api/records/opportunities": [],
      "/api/records/events": [],
    });
    render(<DashboardPage />);
    expect(await screen.findByText(/No open opportunities saved/i)).toBeInTheDocument();
    expect(screen.getByText(/No events saved yet/i)).toBeInTheDocument();
    expect(screen.getByText("No target roles or companies yet.")).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Overview" }).textContent).toContain("0/0");
    expect(screen.getByText("Add a target role, company, or career intention")).toBeInTheDocument();
  });

  it("priority b: targets/intention saved but onboarding answers incomplete -> Onboarding", async () => {
    stubFetch({
      "/api/records/onboarding": { user_id: 1, answers: { target_role: "Backend Engineer" } },
    });
    render(<DashboardPage />);
    expect(await screen.findByText(/Complete the goal questions in onboarding/i)).toBeInTheDocument();
  });

  it("priority d: incomplete roadmap item becomes next action only once a diagnostic attempt exists", async () => {
    stubFetch({
      "/api/records/diagnostic-attempts": [
        { id: 1, role: "Backend Engineer", answers: { q1: "a" }, created_at: "now" },
      ],
    });
    render(<DashboardPage />);
    expect(await screen.findByText(/Complete roadmap item: Build portfolio/i)).toBeInTheDocument();
  });

  it("shows an accessible error state when loading fails", async () => {
    stubFetch({ "/api/records/profile": new Error("session expired") });
    render(<DashboardPage />);
    expect(await screen.findByRole("alert")).toHaveTextContent("session expired");
  });
});
