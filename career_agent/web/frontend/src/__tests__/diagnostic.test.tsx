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

const ROLES = [
  { id: 1, kind: "role", value: "Backend Engineer", created_at: "now" },
  { id: 2, kind: "company", value: "Acme", created_at: "now" },
];

function stubFetch(state: { targets: unknown[]; attempts: unknown[]; failPost: boolean }) {
  return vi.fn((url: unknown, init?: RequestInit) => {
    const u = String(url);
    const method = init?.method ?? "GET";
    const json = (body: unknown, ok = true, status = 200) =>
      Promise.resolve({ ok, status, json: () => Promise.resolve(body) } as Response);
    if (u.includes("/api/records/targets")) return json(state.targets);
    if (u.includes("/api/records/diagnostic-attempts") && method === "GET") return json(state.attempts);
    if (u.includes("/api/records/diagnostic-attempts") && method === "POST") {
      if (state.failPost) return json({ detail: "save failed" }, false, 500);
      const body = JSON.parse(String(init?.body)) as { role: string; answers: Record<string, string> };
      const rec = { id: state.attempts.length + 1, role: body.role, answers: body.answers, created_at: "2026-12-06T10:00:00" };
      state.attempts.push(rec);
      return json(rec, true, 201);
    }
    return json({ detail: "not found" }, false, 404);
  });
}

function fillAllAnswers() {
  for (let i = 1; i <= 5; i++) {
    fireEvent.change(screen.getByLabelText(`Answer for scenario ${i}`), {
      target: { value: "A detailed scenario answer that is comfortably longer than forty characters." },
    });
  }
}

describe("Resume Diagnostic page (Task 8)", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("shows a clear empty state linking to Target Workspace when no roles are saved", async () => {
    vi.stubGlobal("fetch", stubFetch({ targets: [], attempts: [], failPost: false }));
    render(<ResumeDiagnosticPage />);
    expect(await screen.findByText(/Choose a target role first/i)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /go to target workspace/i })).toHaveAttribute("href", "/targets");
  });

  it("presents exactly 5 scenario questions for the saved role and requires answers", async () => {
    vi.stubGlobal("fetch", stubFetch({ targets: ROLES, attempts: [], failPost: false }));
    render(<ResumeDiagnosticPage />);
    expect(await screen.findByLabelText("Target role")).toBeInTheDocument();
    expect(screen.getByText(/Scenario 1 of 5/)).toBeInTheDocument();
    expect(screen.getByText(/Scenario 5 of 5/)).toBeInTheDocument();
    expect(screen.getAllByText(/Backend Engineer/).length).toBeGreaterThanOrEqual(1);

    await userEvent.click(screen.getByRole("button", { name: /submit answers/i }));
    expect((await screen.findAllByText(/please answer this scenario/i)).length).toBe(5);
  });

  it("saves the attempt and shows an honestly labelled transparent mock score with dimensions", async () => {
    const state = { targets: ROLES as unknown[], attempts: [] as unknown[], failPost: false };
    const fetchMock = stubFetch(state);
    vi.stubGlobal("fetch", fetchMock);
    render(<ResumeDiagnosticPage />);
    await screen.findByLabelText("Target role");
    fillAllAnswers();
    await userEvent.click(screen.getByRole("button", { name: /submit answers/i }));

    expect(await screen.findByText(/Practice completion score: 100\/100/i)).toBeInTheDocument();
    expect(screen.getByText(/Local mock practice assessment/i)).toBeInTheDocument();
    expect(screen.getByText(/not a model judgement/i)).toBeInTheDocument();
    expect(screen.getByText(/Answered scenarios: 5\/5/)).toBeInTheDocument();
    const postCall = fetchMock.mock.calls.find(
      ([u, init]) => String(u).includes("/api/records/diagnostic-attempts") && (init as RequestInit)?.method === "POST"
    );
    expect(postCall?.[1]).toMatchObject({ credentials: "include" });
    expect(JSON.parse(String((postCall?.[1] as RequestInit).body)).role).toBe("Backend Engineer");
  });

  it("revision flow: a second submit is labelled as a revision and prior attempts are listed", async () => {
    const state = { targets: ROLES as unknown[], attempts: [] as unknown[], failPost: false };
    vi.stubGlobal("fetch", stubFetch(state));
    render(<ResumeDiagnosticPage />);
    await screen.findByLabelText("Target role");
    fillAllAnswers();
    await userEvent.click(screen.getByRole("button", { name: /submit answers/i }));
    await screen.findByText(/Practice completion score/i);

    await userEvent.click(screen.getByRole("button", { name: /submit answers/i }));
    expect(await screen.findByText(/revision of an earlier attempt/i)).toBeInTheDocument();
    await waitFor(() => expect(screen.getAllByText(/Backend Engineer/).length).toBeGreaterThanOrEqual(2));
  });

  it("shows an accessible error when saving fails", async () => {
    const state = { targets: ROLES as unknown[], attempts: [] as unknown[], failPost: true };
    vi.stubGlobal("fetch", stubFetch(state));
    render(<ResumeDiagnosticPage />);
    await screen.findByLabelText("Target role");
    fillAllAnswers();
    await userEvent.click(screen.getByRole("button", { name: /submit answers/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent("save failed");
  });
});
