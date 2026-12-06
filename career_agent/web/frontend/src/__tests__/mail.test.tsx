import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import MailPage from "@/app/(workspace)/mail/page";

interface TriageRec {
  id: number;
  status: string;
  evidence: string[];
  message_ref: string;
  created_at: string;
}

function makeFetch(state: { records: TriageRec[]; nextId: number }) {
  return vi.fn((url: unknown, init?: RequestInit) => {
    const u = String(url);
    const method = init?.method ?? "GET";
    const json = (body: unknown, ok = true, status = 200) =>
      Promise.resolve({ ok, status, json: () => Promise.resolve(body) } as Response);
    if (u.includes("/api/records/mail-triage/") && method === "DELETE") {
      const id = Number(u.split("/api/records/mail-triage/")[1]);
      state.records = state.records.filter((r) => r.id !== id);
      return Promise.resolve({ ok: true, status: 204, json: () => Promise.resolve({}) } as Response);
    }
    if (u.includes("/api/records/mail-triage") && method === "GET") return json(state.records);
    if (u.includes("/api/records/mail-triage") && method === "POST") {
      const body = JSON.parse(String(init?.body)) as Omit<TriageRec, "id" | "created_at">;
      const rec: TriageRec = { ...body, id: state.nextId++, created_at: "now" };
      state.records.push(rec);
      return json(rec, true, 201);
    }
    if (u.includes("/api/mail/triage") && method === "POST") {
      // deterministic mock mirror: interview message -> actionable with checklist
      return json({
        status: "Interview Scheduled",
        evidence: ["Message contains 'interview'."],
        checklist_48h: ["Re-read the supplied job description.", "Confirm the meeting link and time zone."],
        mock: true,
      });
    }
    return json({ detail: "not found" }, false, 404);
  });
}

describe("Email Triage page", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("states that Gmail OAuth is out of scope", async () => {
    vi.stubGlobal("fetch", makeFetch({ records: [], nextId: 1 }));
    render(<MailPage />);
    expect(await screen.findByText(/gmail oauth is out of scope/i)).toBeInTheDocument();
  });

  it("classifies a message, shows the 48-hour checklist for actionable statuses, and saves the record", async () => {
    const state = { records: [] as TriageRec[], nextId: 1 };
    const fetchMock = makeFetch(state);
    vi.stubGlobal("fetch", fetchMock);
    render(<MailPage />);
    await userEvent.type(
      await screen.findByLabelText("Message"),
      "Your interview is scheduled for Dec 12 at 10:00 IST."
    );
    await userEvent.type(screen.getByLabelText("Reference"), "Acme recruiting");
    await userEvent.type(screen.getByLabelText("Source context"), "Original job posting.");
    await userEvent.click(screen.getByRole("button", { name: "Classify" }));

    expect(await screen.findByText("Interview Scheduled")).toBeInTheDocument();
    expect(screen.getByText("48-hour checklist")).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Save triage record" }));
    expect(await screen.findByText("Record saved")).toBeInTheDocument();
    const postCall = fetchMock.mock.calls.find(
      ([u, init]) => String(u).includes("/api/records/mail-triage") && (init as RequestInit)?.method === "POST"
    );
    expect(JSON.parse(String((postCall?.[1] as RequestInit).body))).toMatchObject({
      status: "Interview Scheduled",
      message_ref: "Acme recruiting",
    });
    expect(postCall?.[1]).toMatchObject({ credentials: "include" });
    // the saved record is listed with its status and the actionable note
    const list = screen.getByRole("list", { name: "Saved triage records list" });
    expect(list).toHaveTextContent("Acme recruiting");
    expect(list).toHaveTextContent(/48-hour checklist from classification applies/i);
  });

  it("lists saved records and requires two-step confirmation to remove one", async () => {
    const state = {
      records: [
        {
          id: 2,
          status: "Selected/Offer/Winner",
          evidence: ["Message contains 'selected'."],
          message_ref: "Acme offer",
          created_at: "now",
        },
      ] as TriageRec[],
      nextId: 3,
    };
    const fetchMock = makeFetch(state);
    vi.stubGlobal("fetch", fetchMock);
    render(<MailPage />);
    await screen.findByText("Acme offer");
    expect(screen.getByText(/social drafts are now available/i)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Remove record Acme offer" }));
    expect(screen.getByText("Acme offer")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Confirm remove record Acme offer" }));
    await waitFor(() => expect(screen.queryByText("Acme offer")).not.toBeInTheDocument());
  });

  it("shows the empty state when no records are saved", async () => {
    vi.stubGlobal("fetch", makeFetch({ records: [], nextId: 1 }));
    render(<MailPage />);
    expect(await screen.findByText(/no triage records saved yet/i)).toBeInTheDocument();
  });
});
