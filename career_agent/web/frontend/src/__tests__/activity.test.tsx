import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import ActivityTrackerPage from "@/app/(workspace)/activity/page";

interface AppRec {
  id: number;
  title: string;
  organization: string;
  status: string;
  url: string;
  date: string;
  created_at: string;
}

function makeFetch(state: { apps: AppRec[]; nextId: number; failGet?: boolean }) {
  return vi.fn((url: unknown, init?: RequestInit) => {
    const u = String(url);
    const method = init?.method ?? "GET";
    const json = (body: unknown, ok = true, status = 200) =>
      Promise.resolve({ ok, status, json: () => Promise.resolve(body) } as Response);
    if (state.failGet && method === "GET") return json({ detail: "db down" }, false, 500);
    if (u.includes("/api/records/applications/") && method === "PATCH") {
      const id = Number(u.split("/api/records/applications/")[1]);
      const body = JSON.parse(String(init?.body)) as { status: string };
      const app = state.apps.find((a) => a.id === id);
      if (!app) return json({ detail: "not found" }, false, 404);
      app.status = body.status;
      return json(app);
    }
    if (u.includes("/api/records/applications/") && method === "DELETE") {
      const id = Number(u.split("/api/records/applications/")[1]);
      state.apps = state.apps.filter((a) => a.id !== id);
      return Promise.resolve({ ok: true, status: 204, json: () => Promise.resolve({}) } as Response);
    }
    if (u.includes("/api/records/applications") && method === "GET") return json(state.apps);
    if (u.includes("/api/records/applications") && method === "POST") {
      const body = JSON.parse(String(init?.body)) as Omit<AppRec, "id" | "created_at">;
      const rec: AppRec = { ...body, id: state.nextId++, created_at: "now" };
      state.apps.push(rec);
      return json(rec, true, 201);
    }
    return json({ detail: "not found" }, false, 404);
  });
}

describe("Activity Tracker page", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("shows loading, then the empty state", async () => {
    vi.stubGlobal("fetch", makeFetch({ apps: [], nextId: 1 }));
    render(<ActivityTrackerPage />);
    expect(screen.getByRole("status")).toHaveTextContent(/loading/i);
    expect(await screen.findByText(/nothing tracked yet/i)).toBeInTheDocument();
  });

  it("shows an accessible error when loading fails", async () => {
    vi.stubGlobal("fetch", makeFetch({ apps: [], nextId: 1, failGet: true }));
    render(<ActivityTrackerPage />);
    expect(await screen.findByRole("alert")).toHaveTextContent("db down");
  });

  it("validates required fields client-side before calling the API", async () => {
    const fetchMock = makeFetch({ apps: [], nextId: 1 });
    vi.stubGlobal("fetch", fetchMock);
    render(<ActivityTrackerPage />);
    await screen.findByText(/nothing tracked yet/i);
    await userEvent.click(screen.getByRole("button", { name: "Add to tracker" }));
    expect(await screen.findByText("Give the application a title.")).toBeInTheDocument();
    expect(screen.getByText("Name the organization or event.")).toBeInTheDocument();
    expect(
      fetchMock.mock.calls.some(([u, init]) => String(u).includes("/api/records/applications") && (init as RequestInit)?.method === "POST")
    ).toBe(false);
  });

  it("rejects a non-HTTPS URL client-side", async () => {
    vi.stubGlobal("fetch", makeFetch({ apps: [], nextId: 1 }));
    render(<ActivityTrackerPage />);
    await screen.findByText(/nothing tracked yet/i);
    await userEvent.type(screen.getByLabelText("Application title"), "SWE");
    await userEvent.type(screen.getByLabelText("Organization or event"), "Acme");
    await userEvent.type(screen.getByLabelText("Application URL"), "http://acme.example/job");
    await userEvent.click(screen.getByRole("button", { name: "Add to tracker" }));
    expect(await screen.findByText(/full https url/i)).toBeInTheDocument();
  });

  it("adds an application and lists it with a status chip", async () => {
    const state = { apps: [] as AppRec[], nextId: 1 };
    const fetchMock = makeFetch(state);
    vi.stubGlobal("fetch", fetchMock);
    render(<ActivityTrackerPage />);
    await screen.findByText(/nothing tracked yet/i);
    await userEvent.type(screen.getByLabelText("Application title"), "SWE");
    await userEvent.type(screen.getByLabelText("Organization or event"), "Acme");
    await userEvent.selectOptions(screen.getByLabelText("Status"), "applied");
    await userEvent.type(screen.getByLabelText("Application URL"), "https://acme.example/jobs/swe");
    await userEvent.click(screen.getByRole("button", { name: "Add to tracker" }));
    expect(await screen.findByText("SWE")).toBeInTheDocument();
    expect(screen.getByText("Saved")).toBeInTheDocument();
    const list = screen.getByRole("list", { name: "Tracked applications list" });
    expect(list).toHaveTextContent("Applied"); // status chip inside the record row
    const postCall = fetchMock.mock.calls.find(
      ([u, init]) => String(u).includes("/api/records/applications") && (init as RequestInit)?.method === "POST"
    );
    expect(JSON.parse(String((postCall?.[1] as RequestInit).body))).toMatchObject({
      title: "SWE",
      organization: "Acme",
      status: "applied",
      url: "https://acme.example/jobs/swe",
    });
    expect(postCall?.[1]).toMatchObject({ credentials: "include" });
  });

  it("changes status through the PATCH endpoint", async () => {
    const state = {
      apps: [
        { id: 3, title: "SWE", organization: "Acme", status: "applied", url: "", date: "", created_at: "now" },
      ] as AppRec[],
      nextId: 4,
    };
    const fetchMock = makeFetch(state);
    vi.stubGlobal("fetch", fetchMock);
    render(<ActivityTrackerPage />);
    await screen.findByText("SWE");
    await userEvent.selectOptions(screen.getByLabelText("Change status of SWE"), "interview");
    const list = screen.getByRole("list", { name: "Tracked applications list" });
    await waitFor(() => expect(list).toHaveTextContent("Interview Scheduled"));
    const patchCall = fetchMock.mock.calls.find(
      ([u, init]) => String(u).includes("/api/records/applications/3") && (init as RequestInit)?.method === "PATCH"
    );
    expect(JSON.parse(String((patchCall?.[1] as RequestInit).body))).toEqual({ status: "interview" });
  });

  it("requires two-step confirmation before removing a record", async () => {
    const state = {
      apps: [
        { id: 3, title: "Old role", organization: "OldCo", status: "rejected", url: "", date: "", created_at: "now" },
      ] as AppRec[],
      nextId: 4,
    };
    const fetchMock = makeFetch(state);
    vi.stubGlobal("fetch", fetchMock);
    render(<ActivityTrackerPage />);
    await screen.findByText("Old role");
    await userEvent.click(screen.getByRole("button", { name: "Remove Old role" }));
    expect(screen.getByText("Old role")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Confirm remove Old role" }));
    await waitFor(() => expect(screen.queryByText("Old role")).not.toBeInTheDocument());
    expect(
      fetchMock.mock.calls.some(
        ([u, init]) => String(u).includes("/api/records/applications/3") && (init as RequestInit)?.method === "DELETE"
      )
    ).toBe(true);
  });
});
