import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import TargetWorkspacePage from "@/app/(workspace)/targets/page";

interface TargetRec {
  id: number;
  kind: "role" | "company";
  value: string;
  created_at: string;
}

function makeFetch(state: { targets: TargetRec[]; failPost: boolean; nextId: number }) {
  return vi.fn((url: unknown, init?: RequestInit) => {
    const u = String(url);
    const method = init?.method ?? "GET";
    const json = (body: unknown, ok = true, status = 200) =>
      Promise.resolve({ ok, status, json: () => Promise.resolve(body) } as Response);

    if (u.includes("/api/records/profile") && method === "GET") {
      return json({
        user_id: 1,
        headline: null,
        location: null,
        goal: null,
        work_mode: null,
        preparation_focus: null,
      });
    }
    if (u.includes("/api/records/profile") && method === "PUT") {
      return json({ user_id: 1 });
    }
    if (u.includes("/api/records/targets") && method === "GET") {
      return json(state.targets);
    }
    if (u.includes("/api/records/targets") && method === "POST") {
      if (state.failPost) return json({ detail: "server exploded" }, false, 500);
      const body = JSON.parse(String(init?.body)) as { kind: "role" | "company"; value: string };
      const rec: TargetRec = { id: state.nextId++, kind: body.kind, value: body.value, created_at: "now" };
      state.targets.push(rec);
      return json(rec, true, 201);
    }
    if (u.includes("/api/records/targets/") && method === "DELETE") {
      const id = Number(u.split("/api/records/targets/")[1]);
      state.targets = state.targets.filter((t) => t.id !== id);
      return Promise.resolve({ ok: true, status: 204, json: () => Promise.resolve({}) } as Response);
    }
    return json({ detail: "not found" }, false, 404);
  });
}

describe("Target Workspace page", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("shows loading, then empty states for roles and companies", async () => {
    vi.stubGlobal("fetch", makeFetch({ targets: [], failPost: false, nextId: 1 }));
    render(<TargetWorkspacePage />);
    expect(screen.getByRole("status")).toHaveTextContent(/loading/i);
    expect(await screen.findByText(/no target roles yet/i)).toBeInTheDocument();
    expect(screen.getByText(/no target companies yet/i)).toBeInTheDocument();
  });

  it("adds a target role through the authenticated API and shows it", async () => {
    const state = { targets: [] as TargetRec[], failPost: false, nextId: 1 };
    const fetchMock = makeFetch(state);
    vi.stubGlobal("fetch", fetchMock);
    render(<TargetWorkspacePage />);
    const input = await screen.findByLabelText("New target role");
    await userEvent.type(input, "Frontend Engineer");
    await userEvent.click(screen.getByRole("button", { name: "Add target role" }));
    expect(await screen.findByText("Frontend Engineer")).toBeInTheDocument();
    const postCall = fetchMock.mock.calls.find(
      ([u, init]) => String(u).includes("/api/records/targets") && (init as RequestInit)?.method === "POST"
    );
    expect(JSON.parse(String((postCall?.[1] as RequestInit).body))).toEqual({ kind: "role", value: "Frontend Engineer" });
    expect(postCall?.[1]).toMatchObject({ credentials: "include" });
  });

  it("requires confirmation before removing a target company", async () => {
    const state = {
      targets: [{ id: 7, kind: "company", value: "Acme", created_at: "now" } as TargetRec],
      failPost: false,
      nextId: 8,
    };
    const fetchMock = makeFetch(state);
    vi.stubGlobal("fetch", fetchMock);
    render(<TargetWorkspacePage />);
    await screen.findByText("Acme");
    await userEvent.click(screen.getByRole("button", { name: "Remove Acme" }));
    // not deleted yet — confirmation shown
    expect(screen.getByText("Acme")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Confirm remove Acme" }));
    await waitFor(() => expect(screen.queryByText("Acme")).not.toBeInTheDocument());
    const deleteCall = fetchMock.mock.calls.find(
      ([u, init]) => String(u).includes("/api/records/targets/7") && (init as RequestInit)?.method === "DELETE"
    );
    expect(deleteCall?.[1]).toMatchObject({ credentials: "include" });
  });

  it("shows an accessible error when adding fails", async () => {
    const state = { targets: [] as TargetRec[], failPost: true, nextId: 1 };
    vi.stubGlobal("fetch", makeFetch(state));
    render(<TargetWorkspacePage />);
    const input = await screen.findByLabelText("New target role");
    await userEvent.type(input, "SWE");
    await userEvent.click(screen.getByRole("button", { name: "Add target role" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("server exploded");
  });

  it("does not save an empty intention, and offers the AI-decide path instead", async () => {
    const state = { targets: [] as TargetRec[], failPost: false, nextId: 1 };
    const fetchMock = makeFetch(state);
    vi.stubGlobal("fetch", fetchMock);
    render(<TargetWorkspacePage />);
    await screen.findByText(/no target roles yet/i);
    // nothing named yet: saving is blocked with the reason on screen
    expect(screen.getByRole("button", { name: "Save intention" })).toBeDisabled();
    expect(screen.getByText(/add a career goal or a target role to save/i)).toBeInTheDocument();
    // the AI-decide path is offered and leads to the discovery diagnostic
    await userEvent.click(screen.getByRole("radio", { name: /let ai decide for me/i }));
    const start = screen.getByRole("link", { name: /start career discovery/i });
    // the choice travels with the link so the diagnostic never asks it again
    expect(start).toHaveAttribute("href", "/resume?mode=career_discovery&autostart=1");
    // choosing it makes the (non-goal) intention fields saveable again
    expect(screen.getByRole("button", { name: "Save intention" })).toBeEnabled();
    expect(fetchMock.mock.calls.some(([, init]) => (init as RequestInit)?.method === "PUT")).toBe(false);
  });

  it("saves career intention with all profile fields via PUT", async () => {
    const state = { targets: [] as TargetRec[], failPost: false, nextId: 1 };
    const fetchMock = makeFetch(state);
    vi.stubGlobal("fetch", fetchMock);
    render(<TargetWorkspacePage />);
    const goal = await screen.findByLabelText("Career goal");
    await userEvent.type(goal, "Backend engineer at a startup");
    await userEvent.selectOptions(screen.getByLabelText("Preferred work mode"), "Hybrid");
    await userEvent.click(screen.getByRole("button", { name: "Save intention" }));
    await screen.findByText("Saved");
    const putCall = fetchMock.mock.calls.find(
      ([u, init]) => String(u).includes("/api/records/profile") && (init as RequestInit)?.method === "PUT"
    );
    expect(JSON.parse(String((putCall?.[1] as RequestInit).body))).toMatchObject({
      goal: "Backend engineer at a startup",
      work_mode: "Hybrid",
    });
  });
});
