import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import { beforeEach, describe, expect, it, vi } from "vitest";

import OnboardingPage from "@/app/(setup)/onboarding/page";
import WorkspaceLayout from "@/app/(workspace)/layout";

const STEPS = ["resume", "details", "experience", "skills", "goal", "review"];

function emptyReviewed() {
  return {
    full_name: null,
    headline: null,
    location: null,
    goal: null,
    work_mode: null,
    experience_level: null,
    preparation_focus: null,
    target_roles: [],
    target_companies: [],
    preferred_locations: [],
    education: [],
    experience: [],
    skills: [],
    projects: [],
    certifications: [],
    achievements: [],
    links: [],
    reviewed_at: null,
    resume: null,
  };
}

const fetchMock = vi.fn((url: unknown, init?: RequestInit) => {
  const u = String(url);
  const method = init?.method ?? "GET";
  const body = typeof init?.body === "string" ? JSON.parse(init.body) : {};
  const ok = (data: unknown, status = 200) => Promise.resolve({ ok: status < 400, status, json: () => Promise.resolve(data) });
  if (u.includes("/api/auth/me")) return ok({ name: "Ada Lovelace", email: "ada@example.com" });
  if (u.includes("/api/health")) return ok({ status: "ok", mock: true });
  if (u.includes("/api/onboarding/state")) return ok(fetchMock.__state);
  if (u.includes("/api/onboarding/advance")) {
    const i = STEPS.indexOf(body.step);
    const last = i === STEPS.length - 1;
    fetchMock.__state = {
      ...fetchMock.__state,
      step: last ? body.step : STEPS[i + 1],
      status: last ? "completed" : "in_progress",
      completed_at: last ? "2026-01-02T00:00:00+00:00" : null,
    };
    return ok(fetchMock.__state);
  }
  if (u.includes("/api/onboarding/back")) {
    fetchMock.__state = { ...fetchMock.__state, step: body.step };
    return ok(fetchMock.__state);
  }
  if (u.includes("/api/profile/draft") && method === "GET") return ok({ draft: fetchMock.__draft, updated_at: "t" });
  if (u.includes("/api/profile/draft") && method === "PUT") {
    fetchMock.__draft = body;
    return ok({ draft: body, updated_at: "t" });
  }
  if (u.includes("/api/profile/submit")) {
    fetchMock.__submitted = body;
    return ok({ ...emptyReviewed(), ...body, reviewed_at: "2026-01-02T00:00:00+00:00" });
  }
  if (u.includes("/api/profile")) return ok(fetchMock.__reviewed);
  if (u.includes("/api/records/resume-metadata")) return ok({ id: 1, ...body });
  if (u.includes("/api/resume/extraction") && method === "GET") {
    return fetchMock.__extraction ? ok(fetchMock.__extraction) : ok({ detail: "No current resume extraction draft." }, 404);
  }
  if (u.includes("/api/resume/extraction") && method === "DELETE") return ok({ removed: { extraction_drafts: 1, resume_metadata: 1 } });
  if (u.includes("/api/resume/upload") && method === "POST") {
    const respond = () =>
      fetchMock.__uploadError
        ? ok({ detail: fetchMock.__uploadError.detail, code: fetchMock.__uploadError.code }, fetchMock.__uploadError.status)
        : ok(fetchMock.__upload);
    if (fetchMock.__uploadDelay) {
      return new Promise((resolve) => setTimeout(() => resolve(respond()), fetchMock.__uploadDelay));
    }
    return respond();
  }
  return ok({ detail: "not found" }, 404);
}) as ReturnType<typeof vi.fn> & {
  __state: Record<string, unknown>;
  __draft: unknown;
  __reviewed: ReturnType<typeof emptyReviewed>;
  __submitted: unknown;
  __extraction: unknown;
  __upload: unknown;
  __uploadError: { detail: string; code: string; status: number } | null;
  __uploadDelay: number;
};

const navigationMocks = vi.hoisted(() => ({ replace: vi.fn(), pathname: "/onboarding" }));

vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: navigationMocks.replace }),
  usePathname: () => navigationMocks.pathname,
  useSearchParams: () => new URLSearchParams(),
}));

vi.mock("next/link", () => ({
  default: ({ href, children, ...props }: { href: string; children: React.ReactNode }) => (
    <a href={href} {...props}>
      {children}
    </a>
  ),
}));

function fileOf(name: string, type: string, size?: number): File {
  const file = new File(["dummy-bytes"], name, { type });
  if (size !== undefined) Object.defineProperty(file, "size", { value: size });
  return file;
}

function callsTo(pathPart: string, method?: string) {
  return fetchMock.mock.calls.filter(
    ([url, init]) => String(url).includes(pathPart) && (method === undefined || (init as RequestInit)?.method === method)
  );
}

function inProgressState(step: string) {
  return { version: 2, step, status: "in_progress", completed_at: null, created_at: "t", updated_at: "t" };
}

function sampleExtraction(nameMismatch = false) {
  const field = (value: unknown, warning: string | null = null) => ({
    value,
    provenance: { source: "resume", run: "run-1" },
    warning,
  });
  return {
    status: "ready",
    mock: true,
    run_id: "run-1",
    resume: { file_name: "ada-cv.pdf", file_type: "application/pdf", size_bytes: 2048, extraction_status: "extracted" },
    parser_version: "pypdf-test",
    schema_version: "resume-extraction-v1",
    created_at: "t",
    expires_at: "t+24h",
    name_mismatch: nameMismatch,
    fields: {
      full_name: field("Ada Lovelace"),
      location: field("Bengaluru"),
      experience_level: field("fresher"),
      links: [field({ label: "GitHub", url: "https://github.com/adalovelace" })],
      education: [field({ institution: "Example University", degree: "B.Tech", branch: "CSE", start_year: "2022", end_year: "2026", grade: null }, "years approximate")],
      experience: [],
      skills: [field("Python"), field("SQL")],
      projects: [],
      certifications: [],
      achievements: [],
    },
  };
}

describe("Task 15/16 multi-step setup flow", () => {
  beforeEach(() => {
    fetchMock.mockClear();
    fetchMock.__state = inProgressState("resume");
    fetchMock.__draft = null;
    fetchMock.__reviewed = emptyReviewed();
    fetchMock.__submitted = undefined;
    fetchMock.__extraction = null;
    fetchMock.__upload = sampleExtraction();
    fetchMock.__uploadError = null;
    fetchMock.__uploadDelay = 0;
    navigationMocks.replace.mockClear();
    vi.stubGlobal("fetch", fetchMock);
  });

  it("resume-first screen: offers file select and continue, honest privacy copy", async () => {
    render(<OnboardingPage />);
    expect(await screen.findByText("Resume (optional)")).toBeInTheDocument();
    expect(screen.getByText(/raw file and raw text are never stored/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Continue" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Back" })).toBeDisabled();
  });

  it("validates PDF/DOCX client-side (type, empty, >10 MB) without any upload call", async () => {
    render(<OnboardingPage />);
    await screen.findByText("Resume (optional)");
    const input = screen.getByLabelText("Resume file");

    fireEvent.change(input, { target: { files: [fileOf("cv.txt", "text/plain")] } });
    expect(screen.getByRole("alert")).toHaveTextContent("Unsupported file type");
    fireEvent.change(input, { target: { files: [fileOf("empty.pdf", "application/pdf", 0)] } });
    expect(screen.getByRole("alert")).toHaveTextContent("empty");
    fireEvent.change(input, { target: { files: [fileOf("big.pdf", "application/pdf", 11 * 1024 * 1024)] } });
    expect(screen.getByRole("alert")).toHaveTextContent("10 MB");
    expect(callsTo("/api/resume/upload")).toHaveLength(0);
  });

  it("uploads to the authenticated multipart endpoint, shows stages, and prefills the draft from the extraction", async () => {
    fetchMock.__uploadDelay = 120;
    render(<OnboardingPage />);
    await screen.findByText("Resume (optional)");
    const input = screen.getByLabelText("Resume file");
    fireEvent.change(input, { target: { files: [fileOf("ada-cv.pdf", "application/pdf", 2048)] } });

    // Honest stage appears while the request is in flight.
    expect(await screen.findByText("Uploading…")).toBeInTheDocument();
    expect(await screen.findByText("Ready for review")).toBeInTheDocument();
    const uploadCalls = callsTo("/api/resume/upload", "POST");
    expect(uploadCalls).toHaveLength(1);
    expect((uploadCalls[0][1] as RequestInit).body).toBeInstanceOf(FormData);

    // The draft was prefilled from the server-owned extraction.
    await waitFor(() => {
      const puts = callsTo("/api/profile/draft", "PUT");
      expect(puts.length).toBeGreaterThan(0);
      const body = JSON.parse(String(puts[puts.length - 1][1]?.body));
      expect(body.full_name).toBe("Ada Lovelace");
      expect(body.location).toBe("Bengaluru");
      expect(body.skills).toEqual(["Python", "SQL"]);
      expect(body.education[0].institution).toBe("Example University");
      expect(body.links[0].url).toBe("https://github.com/adalovelace");
      expect(body).not.toHaveProperty("provenance");
    }, { timeout: 3000 });
  });

  it("upload failure shows recoverable Retry / Replace resume / Continue manually", async () => {
    fetchMock.__uploadError = { detail: "The PDF looks truncated or malformed.", code: "truncated", status: 422 };
    render(<OnboardingPage />);
    await screen.findByText("Resume (optional)");
    fireEvent.change(screen.getByLabelText("Resume file"), { target: { files: [fileOf("broken.pdf", "application/pdf", 100)] } });
    expect(await screen.findByRole("alert")).toHaveTextContent("truncated or malformed");
    expect(screen.getByRole("button", { name: "Retry" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Replace resume" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Continue manually" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Continue manually" }));
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Continue" }));
    expect(await screen.findByText("Basic details")).toBeInTheDocument();
  });

  it("parsed-name mismatch warns and allows manual continuation without identity claims", async () => {
    fetchMock.__upload = sampleExtraction(true);
    render(<OnboardingPage />);
    await screen.findByText("Resume (optional)");
    fireEvent.change(screen.getByLabelText("Resume file"), { target: { files: [fileOf("ada-cv.pdf", "application/pdf", 2048)] } });
    const warning = await screen.findByRole("alert");
    expect(warning).toHaveTextContent("differs from your account name");
    expect(warning).toHaveTextContent("confirm this resume is yours");
    expect(warning.textContent?.toLowerCase()).not.toContain("fraud");
    expect(screen.queryByText(/verified/i)).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "It is my resume — continue" }));
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("Continue advances the server-owned step (resume -> details) and Back records the back transition", async () => {
    render(<OnboardingPage />);
    await screen.findByText("Resume (optional)");
    fireEvent.click(screen.getByRole("button", { name: "Continue" }));
    expect(await screen.findByText("Basic details")).toBeInTheDocument();
    const advanceCalls = callsTo("/api/onboarding/advance", "POST");
    expect(advanceCalls).toHaveLength(1);
    expect(JSON.parse(String(advanceCalls[0][1]?.body))).toEqual({ step: "resume" });

    fireEvent.click(screen.getByRole("button", { name: "Back" }));
    await screen.findByText("Resume (optional)");
    const backCalls = callsTo("/api/onboarding/back", "POST");
    expect(backCalls).toHaveLength(1);
    expect(JSON.parse(String(backCalls[0][1]?.body))).toEqual({ step: "resume" });
  });

  it("refresh-resume: server-recorded step 'goal' renders the goal step directly", async () => {
    fetchMock.__state = inProgressState("goal");
    render(<OnboardingPage />);
    expect(await screen.findByText("Career goal & preferences")).toBeInTheDocument();
    expect(screen.getByText("Step 5 of 6: Career goal & preferences")).toBeInTheDocument();
  });

  it("goal step: filtered accessible suggestions, free text, 5-location limit, duplicate prevention", async () => {
    fetchMock.__state = inProgressState("goal");
    render(<OnboardingPage />);
    await screen.findByText("Career goal & preferences");

    // Suggestions filter as you type; keyboard select works.
    const rolesInput = screen.getByLabelText("Target roles");
    fireEvent.change(rolesInput, { target: { value: "back" } });
    expect(await screen.findByRole("option", { name: "Backend Engineer" })).toBeInTheDocument();
    fireEvent.keyDown(rolesInput, { key: "ArrowDown" });
    fireEvent.keyDown(rolesInput, { key: "Enter" });
    // The suggestion was added as a chip.
    expect(await screen.findByText("Backend Engineer")).toBeInTheDocument();

    // Free text / Other path always works.
    fireEvent.change(rolesInput, { target: { value: "Wizard" } });
    fireEvent.keyDown(rolesInput, { key: "Enter" });
    expect(await screen.findByText("Wizard")).toBeInTheDocument();

    // Preferred locations: max 5 enforced client-side.
    const locInput = screen.getByLabelText(/Preferred locations/);
    for (const city of ["Bengaluru", "Pune", "Chennai", "Mumbai", "Hyderabad"]) {
      fireEvent.change(locInput, { target: { value: city } });
      fireEvent.keyDown(locInput, { key: "Enter" });
    }
    fireEvent.change(locInput, { target: { value: "Kochi" } });
    fireEvent.keyDown(locInput, { key: "Enter" });
    expect(await screen.findByRole("alert")).toHaveTextContent("at most 5");
    // Duplicate (normalized) rejected.
    fireEvent.change(locInput, { target: { value: " bengaluru " } });
    fireEvent.keyDown(locInput, { key: "Enter" });
    expect((await screen.findAllByRole("alert")).some((el) => el.textContent?.includes("already in your list"))).toBe(true);
  });

  it("details step: add and remove an education entry with two-step confirm", async () => {
    fetchMock.__state = inProgressState("details");
    render(<OnboardingPage />);
    await screen.findByText("Basic details");
    fireEvent.click(screen.getByRole("button", { name: "Add education" }));
    fireEvent.change(screen.getByLabelText("Institution"), { target: { value: "Example University" } });
    fireEvent.change(screen.getByLabelText("Degree"), { target: { value: "B.Tech" } });
    fireEvent.click(screen.getByRole("button", { name: "Add entry" }));
    expect(await screen.findByText("Example University")).toBeInTheDocument();
    // Two-step destructive confirm: first click arms, second removes.
    const remove = screen.getByRole("button", { name: "Remove" });
    fireEvent.click(remove);
    expect(screen.getByText("Example University")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Click again to confirm/ }));
    await waitFor(() => expect(screen.queryByText("Example University")).not.toBeInTheDocument());
  });

  it("review step: honest per-value states, then final submit posts the draft (no provenance) and redirects", async () => {
    fetchMock.__state = inProgressState("review");
    fetchMock.__draft = {
      full_name: "Ada Lovelace",
      location: "Bengaluru",
      experience_level: "fresher",
      goal: "Backend engineer",
      work_mode: "Hybrid",
      target_roles: ["Backend Engineer"],
      target_companies: [],
      preferred_locations: ["Bengaluru"],
      education: [{ institution: "Example University", degree: "B.Tech", branch: null, start_year: "2022", end_year: "2026", grade: null }],
      experience: [],
      skills: ["Python"],
      projects: [],
      certifications: [],
      achievements: [],
      links: [],
    };
    render(<OnboardingPage />);
    expect(await screen.findByText(/Review & submit/)).toBeInTheDocument();
    // Honest states: filled values are "Manually entered", empty ones "Missing — add manually".
    expect(screen.getAllByText("Manually entered").length).toBeGreaterThanOrEqual(5);
    expect(screen.getAllByText("Missing — add manually").length).toBeGreaterThanOrEqual(1);
    expect(screen.queryByText("From resume · needs review")).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Confirm and save profile" }));
    await waitFor(() => expect(navigationMocks.replace).toHaveBeenCalledWith("/dashboard"));
    const submitCalls = callsTo("/api/profile/submit", "POST");
    expect(submitCalls).toHaveLength(1);
    const body = JSON.parse(String(submitCalls[0][1]?.body));
    expect(body.full_name).toBe("Ada Lovelace");
    expect(body).not.toHaveProperty("provenance");
    expect(body.education[0]).not.toHaveProperty("provenance");
    expect(body).not.toHaveProperty("user_id");
  });

  it("review step shows honest resume marks: From resume / Uncertain / Missing, never a verified name", async () => {
    fetchMock.__state = inProgressState("review");
    fetchMock.__extraction = sampleExtraction();
    render(<OnboardingPage />);
    expect(await screen.findByText(/Review & submit/)).toBeInTheDocument();
    expect(screen.getAllByText("From resume · needs review").length).toBeGreaterThanOrEqual(4);
    expect(screen.getByText("Uncertain — please verify")).toBeInTheDocument();
    expect(screen.getAllByText("Missing — add manually").length).toBeGreaterThanOrEqual(1);
    expect(screen.queryByText(/verified/i)).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Confirm and save profile" }));
    await waitFor(() => expect(navigationMocks.replace).toHaveBeenCalledWith("/dashboard"));
    const body = JSON.parse(String(callsTo("/api/profile/submit", "POST")[0][1]?.body));
    expect(body.full_name).toBe("Ada Lovelace");
    expect(body).not.toHaveProperty("provenance");
  });

  it("editing a completed profile shows a Cancel edit action and submits nothing until confirmed", async () => {
    fetchMock.__state = { version: 2, step: "review", status: "completed", completed_at: "t", created_at: "t", updated_at: "t" };
    fetchMock.__draft = {
      full_name: "Ada Lovelace", location: "Bengaluru", experience_level: "fresher", goal: "Backend engineer",
      work_mode: "Hybrid", target_roles: ["Backend Engineer"], target_companies: [], preferred_locations: ["Bengaluru"],
      education: [], experience: [], skills: ["Python"], projects: [], certifications: [], achievements: [], links: [],
    };
    render(<OnboardingPage />);
    await screen.findByText(/Review & submit/);
    expect(screen.getByRole("link", { name: "Cancel edit" })).toHaveAttribute("href", "/profile");
    expect(callsTo("/api/profile/submit", "POST")).toHaveLength(0);
  });

  it("autosaves the draft through the authenticated API and shows save state", async () => {
    fetchMock.__state = inProgressState("details");
    render(<OnboardingPage />);
    await screen.findByText("Basic details");
    fireEvent.change(screen.getByLabelText("Full name"), { target: { value: "Ada Lovelace" } });
    await waitFor(() => expect(callsTo("/api/profile/draft", "PUT").length).toBeGreaterThanOrEqual(1), { timeout: 3000 });
    expect(await screen.findByText("Draft saved")).toBeInTheDocument();
    const putBody = JSON.parse(String(callsTo("/api/profile/draft", "PUT")[0][1]?.body));
    expect(putBody.full_name).toBe("Ada Lovelace");
    expect(putBody).not.toHaveProperty("user_id");
  });

  it("submit failure shows an honest error and allows retry", async () => {
    fetchMock.__state = inProgressState("review");
    const original = fetchMock.getMockImplementation();
    fetchMock.mockImplementation((url: unknown, init?: RequestInit) => {
      if (String(url).includes("/api/profile/submit")) {
        return Promise.resolve({ ok: false, status: 422, json: () => Promise.resolve({ detail: "Duplicate preferred location entry" }) });
      }
      return original?.(url, init) as ReturnType<typeof fetchMock>;
    });
    render(<OnboardingPage />);
    await screen.findByText(/Review & submit/);
    fireEvent.click(screen.getByRole("button", { name: "Confirm and save profile" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Duplicate preferred location entry");
    expect(navigationMocks.replace).not.toHaveBeenCalledWith("/dashboard");
  });
});

describe("signed-out onboarding protection", () => {
  beforeEach(() => {
    fetchMock.mockClear();
    navigationMocks.replace.mockClear();
    vi.stubGlobal(
      "fetch",
      vi.fn((url: unknown) => {
        const u = String(url);
        if (u.includes("/api/auth/me")) {
          return Promise.resolve({ ok: false, status: 401, json: () => Promise.resolve({ detail: "no session" }) });
        }
        return Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve({ detail: "not found" }) });
      })
    );
  });

  it("redirects to /sign-in and renders no workspace content without a backend session", async () => {
    render(
      <WorkspaceLayout>
        <div>Resume Onboarding content</div>
      </WorkspaceLayout>
    );
    await waitFor(() => expect(navigationMocks.replace).toHaveBeenCalledWith("/sign-in?next=%2Fonboarding"));
    expect(screen.queryByText("Resume Onboarding content")).not.toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("Verifying session");
  });
});
