import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { beforeEach, describe, expect, it, vi } from "vitest";

import JobsPage from "@/app/(workspace)/jobs/page";

const RESULT = {
  gaps: [{ skill: "DSA", evidence: "The JD requires DSA; the resume does not evidence it." }],
  resources: ["Practice source: https://practice.example.com/dsa"],
  mock: true,
};

const FOR_YOU = {
  basis: {
    profile_reviewed: true,
    resume_on_file: true,
    resume_file_name: "ada-cv.pdf",
    experience_level: "fresher",
    skills: ["Python", "SQL"],
    target_roles: ["Backend Engineer"],
    target_companies: [],
    goal: null,
  },
  jobs: [
    {
      id: 1,
      title: "Backend Engineer Intern",
      organization: "Acme",
      kind: "job",
      status: "open",
      url: "https://acme.example/jobs/1",
      date: "",
      note: "Python APIs",
      source_title: null,
      source_url: null,
      matched_skills: ["Python"],
      matched_interests: ["Backend Engineer"],
      matched_companies: [],
      score: 3,
    },
  ],
  suggestions: [
    {
      rank: 1,
      family: "Software Engineering",
      why: ["Recorded profile skill Python matches this family."],
      evidence_gaps: ["No recorded planning evidence yet."],
      matched_skills: ["Python", "SQL"],
      skills_total: 2,
      match_percent: 100,
      session_id: 3,
    },
  ],
  note: "Only opportunities you saved are shown.",
  mock: true,
};

const REVIEWED = {
  full_name: "Ada Lovelace",
  headline: null,
  location: "Bengaluru",
  goal: null,
  work_mode: null,
  experience_level: "fresher",
  preparation_focus: null,
  target_roles: ["Backend Engineer"],
  target_companies: [],
  preferred_locations: [],
  education: [],
  experience: [],
  skills: [{ value: "Python", provenance: "manual" }, { value: "SQL", provenance: "manual" }],
  projects: [],
  certifications: [],
  achievements: [],
  links: [],
  reviewed_at: "2026-12-08T10:00:00Z",
  resume: { id: 1, file_name: "ada-cv.pdf", file_type: "application/pdf", size_bytes: 10, extraction_status: "extracted", created_at: "t" },
};

function okJson(body: unknown) {
  return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(body) } as Response);
}

function stubFetch(overrides: { failMatch?: boolean } = {}) {
  const fetchMock = vi.fn((url: unknown, init?: RequestInit) => {
    const u = String(url);
    const method = init?.method ?? "GET";
    if (u.includes("/api/jobs/discover")) {
      return okJson({
        jobs: [
          {
            title: "Graduate Backend Engineer — Acme Careers",
            url: "https://acme.example/careers/backend",
            snippet: "We need Python, SQL and Docker.",
            query: "Backend Engineer jobs",
            organization: "Acme",
            published_date: "",
            apply_kind: "company_career_page",
            apply_url: "https://acme.example/careers/backend",
            apply_label: "Apply on the company career page (acme.example)",
            source_host: "acme.example",
            source_kind: "official",
            matched_skills: ["Python", "SQL"],
            missing_skills: ["docker"],
            skills_mentioned: 3,
            match_percent: 67,
          },
        ],
        queries: ["Backend Engineer jobs Bengaluru"],
        provider: "tavily",
        fetched_at: "2026-12-13T14:00:00Z",
        note: "Real postings found on the web just now.",
      });
    }
    if (u.includes("/api/jobs/for-you")) return okJson(FOR_YOU);
    if (u.includes("/api/profile")) return okJson(REVIEWED);
    if (u.includes("/api/records/applications") && method === "POST") return okJson({ id: 9 });
    if (u.includes("/api/jobs/match")) {
      if (overrides.failMatch) {
        return Promise.resolve({
          ok: false,
          status: 502,
          json: () => Promise.resolve({ detail: "Private model request failed: endpoint unreachable" }),
        } as Response);
      }
      return okJson(RESULT);
    }
    return okJson({});
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function fillForm() {
  fireEvent.change(screen.getByLabelText("Job descriptions"), { target: { value: "JD one: DSA.\n\nJD two: Git workflows." } });
  fireEvent.change(screen.getByLabelText("Source context"), { target: { value: "Context: https://practice.example.com/dsa" } });
}

describe("Jobs page", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("shows saved jobs ranked by the profile, with no resume paste asked for", async () => {
    stubFetch();
    render(<JobsPage />);
    const list = await screen.findByRole("list", { name: "Jobs for you list" });
    expect(within(list).getByText("Backend Engineer Intern")).toBeInTheDocument();
    expect(within(list).getByText("Matches your profile")).toBeInTheDocument();
    expect(within(list).getByText("Python")).toBeInTheDocument();
    expect(screen.getByText("Resume on file: ada-cv.pdf")).toBeInTheDocument();
    // the profile is the input now — there is no resume textarea anywhere
    expect(screen.queryByLabelText("Resume text")).not.toBeInTheDocument();
    expect(screen.getByText("Results appear here.")).toBeInTheDocument();
  });

  it("searches the web by itself on load and shows real postings ranked by profile match", async () => {
    stubFetch();
    render(<JobsPage />);
    // no click needed: the live search runs once the goal is known
    const results = await screen.findByRole("list", { name: "Live job results" });
    expect(within(results).getByText(/Graduate Backend Engineer/)).toBeInTheDocument();
    expect(within(results).getByText("67% skill match")).toBeInTheDocument();
    expect(within(results).getByText("Official career page")).toBeInTheDocument();
    expect(within(results).getByText(/How to apply: Apply on the company career page/)).toBeInTheDocument();
    expect(within(results).getByText("docker")).toBeInTheDocument();
    expect(within(results).getByRole("link", { name: /Apply on the company career page/ })).toHaveAttribute(
      "href",
      "https://acme.example/careers/backend"
    );
  });

  it("shows model-suggested roles with an evidence score, and applying saves a tracked application with a preparation plan", async () => {
    const fetchMock = stubFetch();
    render(<JobsPage />);
    const roles = await screen.findByRole("list", { name: "Suggested roles list" });
    expect(within(roles).getByText("1. Software Engineering")).toBeInTheDocument();
    expect(within(roles).getByText("100% of your skills fit")).toBeInTheDocument();
    expect(within(roles).getByText(/never a hiring or selection chance/i)).toBeInTheDocument();
    await userEvent.click(within(roles).getByRole("button", { name: /i applied/i }));
    expect(await screen.findByLabelText("How to prepare")).toHaveTextContent("Saved as applied: Software Engineering");
    const applyCall = fetchMock.mock.calls.find(
      ([u, init]) => String(u).includes("/api/records/applications") && (init as RequestInit)?.method === "POST"
    );
    expect(JSON.parse(String((applyCall?.[1] as RequestInit).body))).toMatchObject({
      title: "Software Engineering",
      status: "applied",
    });
  });

  it("submits the profile summary built from the reviewed profile, not a pasted resume", async () => {
    const fetchMock = stubFetch();
    render(<JobsPage />);
    await screen.findByRole("list", { name: "Jobs for you list" });
    fillForm();
    const button = screen.getByRole("button", { name: "Match jobs" });
    expect(button).toBeEnabled();
    fireEvent.click(button);

    const results = await screen.findByLabelText("Match results");
    expect(within(results).getByText("DSA")).toBeInTheDocument();
    expect(within(results).getByText(/JD requires DSA/)).toBeInTheDocument();

    const call = fetchMock.mock.calls.find(([u]) => String(u).includes("/api/jobs/match"));
    expect(call).toBeDefined();
    expect(call?.[1]).toMatchObject({ method: "POST", credentials: "include" });
    const body = JSON.parse(String(call?.[1]?.body));
    expect(body.resume_text).toContain("Ada Lovelace");
    expect(body.resume_text).toContain("Skills: Python, SQL");
    expect(body.target_role).toBe("Backend Engineer");
    expect(body.job_descriptions).toEqual(["JD one: DSA.", "JD two: Git workflows."]);
  });

  it("shows the backend error detail in an alert and never fabricates results", async () => {
    stubFetch({ failMatch: true });
    render(<JobsPage />);
    await screen.findByRole("list", { name: "Jobs for you list" });
    fillForm();
    fireEvent.click(screen.getByRole("button", { name: "Match jobs" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Private model request failed: endpoint unreachable");
    expect(screen.getByText("Results appear here.")).toBeInTheDocument();
    expect(screen.queryByText("DSA")).not.toBeInTheDocument();
  });
});
