import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import PostsPage from "@/app/(workspace)/posts/page";

interface DraftRec {
  id: number;
  platform: "linkedin" | "x";
  content: string;
  created_at: string;
}

function makeFetch(state: {
  triage: { status: string }[];
  apps: { status: string }[];
  drafts: DraftRec[];
  nextId: number;
  failSave?: boolean;
}) {
  return vi.fn((url: unknown, init?: RequestInit) => {
    const u = String(url);
    const method = init?.method ?? "GET";
    const json = (body: unknown, ok = true, status = 200) =>
      Promise.resolve({ ok, status, json: () => Promise.resolve(body) } as Response);
    if (u.includes("/api/records/mail-triage") && method === "GET") return json(state.triage);
    if (u.includes("/api/records/applications") && method === "GET") return json(state.apps);
    if (u.includes("/api/records/social-drafts/") && method === "DELETE") {
      const id = Number(u.split("/api/records/social-drafts/")[1]);
      state.drafts = state.drafts.filter((d) => d.id !== id);
      return Promise.resolve({ ok: true, status: 204, json: () => Promise.resolve({}) } as Response);
    }
    if (u.includes("/api/records/social-drafts") && method === "GET") return json(state.drafts);
    if (u.includes("/api/records/social-drafts") && method === "POST") {
      if (state.failSave) return json({ detail: "Record a selection, offer, or win first" }, false, 422);
      const body = JSON.parse(String(init?.body)) as Omit<DraftRec, "id" | "created_at">;
      const rec: DraftRec = { ...body, id: state.nextId++, created_at: "now" };
      state.drafts.push(rec);
      return json(rec, true, 201);
    }
    if (u.includes("/api/posts/draft") && method === "POST") {
      return json({
        linkedin: "LinkedIn draft text",
        x: "X draft text",
        mock: true,
      });
    }
    return json({ detail: "not found" }, false, 404);
  });
}

describe("Social Drafts page", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("hides the form and explains the gate when no selection is recorded", async () => {
    vi.stubGlobal("fetch", makeFetch({ triage: [], apps: [{ status: "interview" }], drafts: [], nextId: 1 }));
    render(<PostsPage />);
    expect(await screen.findByText(/drafts unlock after a recorded selection/i)).toBeInTheDocument();
    expect(screen.queryByLabelText("Selection / offer / win details")).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Go to Email Triage" })).toHaveAttribute("href", "/mail");
    expect(screen.getByRole("link", { name: "Go to Activity Tracker" })).toHaveAttribute("href", "/activity");
  });

  it("offers drafting after a recorded selection and saves both platform drafts", async () => {
    const state = {
      triage: [{ status: "Selected/Offer/Winner" }],
      apps: [] as { status: string }[],
      drafts: [] as DraftRec[],
      nextId: 1,
    };
    const fetchMock = makeFetch(state);
    vi.stubGlobal("fetch", fetchMock);
    render(<PostsPage />);
    const details = await screen.findByLabelText("Selection / offer / win details");
    await userEvent.type(details, "Selected for the graduate program in the supplied context.");
    await userEvent.type(screen.getByLabelText("Source context"), "Offer mail.");
    await userEvent.click(screen.getByRole("button", { name: "Draft posts" }));

    expect(await screen.findByText("Drafts saved")).toBeInTheDocument();
    expect(screen.getByText("LinkedIn draft")).toBeInTheDocument(); // result card heading
    expect(screen.getByText("X draft")).toBeInTheDocument();
    const saveCalls = fetchMock.mock.calls.filter(
      ([u, init]) => String(u).includes("/api/records/social-drafts") && (init as RequestInit)?.method === "POST"
    );
    expect(saveCalls).toHaveLength(2);
    expect(saveCalls.map(([, init]) => JSON.parse(String((init as RequestInit).body)).platform).sort()).toEqual([
      "linkedin",
      "x",
    ]);
    const list = screen.getByRole("list", { name: "Saved drafts list" });
    expect(list).toHaveTextContent("LinkedIn draft text");
    expect(list).toHaveTextContent("X draft text");
  });

  it("unlocks via a selected application as well", async () => {
    vi.stubGlobal(
      "fetch",
      makeFetch({ triage: [], apps: [{ status: "selected" }], drafts: [], nextId: 1 })
    );
    render(<PostsPage />);
    expect(await screen.findByLabelText("Selection / offer / win details")).toBeInTheDocument();
  });

  it("surfaces the server-side gate error when saving a draft is refused", async () => {
    const state = {
      triage: [{ status: "Selected/Offer/Winner" }],
      apps: [] as { status: string }[],
      drafts: [] as DraftRec[],
      nextId: 1,
      failSave: true,
    };
    vi.stubGlobal("fetch", makeFetch(state));
    render(<PostsPage />);
    await userEvent.type(await screen.findByLabelText("Selection / offer / win details"), "Selected.");
    await userEvent.type(screen.getByLabelText("Source context"), "Offer mail.");
    await userEvent.click(screen.getByRole("button", { name: "Draft posts" }));
    await waitFor(() =>
      expect(screen.getByRole("alert")).toHaveTextContent(/record a selection, offer, or win first/i)
    );
  });
});
