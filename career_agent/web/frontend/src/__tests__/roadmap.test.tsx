import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import RoadmapPage from "@/app/(workspace)/roadmap/page";

interface SourceRec {
  id: number;
  kind: string;
  title: string;
  url: string;
  note: string;
  created_at: string;
}

interface ItemRec {
  id: number;
  title: string;
  source_id: number | null;
  done: number;
  created_at: string;
  completed_at: string | null;
  source_title: string | null;
  source_url: string | null;
}

interface State {
  sources: SourceRec[];
  items: ItemRec[];
  nextSourceId: number;
  nextItemId: number;
  failGet: boolean;
  failSourcePost: boolean;
}

function makeSource(id: number, overrides: Partial<SourceRec> = {}): SourceRec {
  return {
    id,
    kind: "course",
    title: `Source ${id}`,
    url: `https://example.com/s${id}`,
    note: "",
    created_at: "2026-12-06T10:00:00+00:00",
    ...overrides,
  };
}

function makeItem(id: number, source: SourceRec | null, overrides: Partial<ItemRec> = {}): ItemRec {
  return {
    id,
    title: `Action ${id}`,
    source_id: source?.id ?? null,
    done: 0,
    created_at: "2026-12-06T10:00:00+00:00",
    completed_at: null,
    source_title: source?.title ?? null,
    source_url: source?.url ?? null,
    ...overrides,
  };
}

function makeFetch(state: State) {
  return vi.fn((url: unknown, init?: RequestInit) => {
    const u = String(url);
    const method = init?.method ?? "GET";
    const json = (body: unknown, ok = true, status = 200) =>
      Promise.resolve({ ok, status, json: () => Promise.resolve(body) } as Response);

    if (state.failGet && method === "GET") return json({ detail: "db down" }, false, 500);
    if (u.includes("/api/records/sources") && method === "GET") return json(state.sources);
    if (u.includes("/api/records/sources") && method === "POST") {
      if (state.failSourcePost) return json({ detail: "server exploded" }, false, 500);
      const body = JSON.parse(String(init?.body)) as Omit<SourceRec, "id" | "created_at">;
      const rec = makeSource(state.nextSourceId++, body);
      state.sources.push(rec);
      return json(rec, true, 201);
    }
    if (u.includes("/api/records/sources/") && method === "DELETE") {
      const id = Number(u.split("/api/records/sources/")[1]);
      state.sources = state.sources.filter((s) => s.id !== id);
      return Promise.resolve({ ok: true, status: 204, json: () => Promise.resolve({}) } as Response);
    }
    if (u.includes("/api/records/roadmap") && method === "GET") return json(state.items);
    if (u.includes("/api/records/roadmap") && method === "POST") {
      const body = JSON.parse(String(init?.body)) as { title: string; source_id: number };
      const source = state.sources.find((s) => s.id === body.source_id) ?? null;
      const rec = makeItem(state.nextItemId++, source, { title: body.title });
      state.items.push(rec);
      return json(rec, true, 201);
    }
    if (u.includes("/api/records/roadmap/") && method === "PATCH") {
      const id = Number(u.split("/api/records/roadmap/")[1]);
      const body = JSON.parse(String(init?.body)) as { done: boolean };
      const item = state.items.find((i) => i.id === id);
      if (!item) return json({ detail: "not found" }, false, 404);
      item.done = body.done ? 1 : 0;
      item.completed_at = body.done ? "2026-12-06T12:00:00+00:00" : null;
      return json(item);
    }
    if (u.includes("/api/records/roadmap/") && method === "DELETE") {
      const id = Number(u.split("/api/records/roadmap/")[1]);
      state.items = state.items.filter((i) => i.id !== id);
      return Promise.resolve({ ok: true, status: 204, json: () => Promise.resolve({}) } as Response);
    }
    return json({ detail: "not found" }, false, 404);
  });
}

function freshState(overrides: Partial<State> = {}): State {
  return {
    sources: [],
    items: [],
    nextSourceId: 1,
    nextItemId: 1,
    failGet: false,
    failSourcePost: false,
    ...overrides,
  };
}

describe("Roadmap page", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("shows loading, then the no-source empty state with the source-entry flow", async () => {
    vi.stubGlobal("fetch", makeFetch(freshState()));
    render(<RoadmapPage />);
    expect(screen.getByRole("status")).toHaveTextContent(/loading/i);
    expect(await screen.findByText(/no sources yet/i)).toBeInTheDocument();
    expect(screen.getByText(/no actions yet/i)).toBeInTheDocument();
    expect(screen.getByText(/save your first source/i)).toBeInTheDocument();
    // the small source-entry flow is present, with the honest label
    expect(screen.getByLabelText("Source title")).toBeInTheDocument();
    expect(screen.getByLabelText("Source URL")).toBeInTheDocument();
    expect(screen.getAllByText("User-supplied source").length).toBeGreaterThan(0);
    expect(screen.getByText(/does not web-verify/i)).toBeInTheDocument();
  });

  it("shows an accessible error when loading fails", async () => {
    vi.stubGlobal("fetch", makeFetch(freshState({ failGet: true })));
    render(<RoadmapPage />);
    expect(await screen.findByRole("alert")).toHaveTextContent("db down");
  });

  it("adds a user-supplied source and lists it with provenance label", async () => {
    const state = freshState();
    const fetchMock = makeFetch(state);
    vi.stubGlobal("fetch", fetchMock);
    render(<RoadmapPage />);
    await screen.findByText(/no sources yet/i);
    await userEvent.type(screen.getByLabelText("Source title"), "DSA course");
    await userEvent.type(screen.getByLabelText("Source URL"), "https://example.com/dsa");
    await userEvent.selectOptions(screen.getByLabelText("Source kind"), "practice");
    await userEvent.click(screen.getByRole("button", { name: "Save source" }));
    expect(await screen.findByText("DSA course")).toBeInTheDocument();
    expect(screen.getByText("Source saved")).toBeInTheDocument();
    const postCall = fetchMock.mock.calls.find(
      ([u, init]) => String(u).includes("/api/records/sources") && (init as RequestInit)?.method === "POST"
    );
    expect(JSON.parse(String((postCall?.[1] as RequestInit).body))).toEqual({
      kind: "practice",
      title: "DSA course",
      url: "https://example.com/dsa",
      note: "",
    });
    expect(postCall?.[1]).toMatchObject({ credentials: "include" });
  });

  it("rejects a non-HTTPS source URL client-side without calling the API", async () => {
    const state = freshState();
    const fetchMock = makeFetch(state);
    vi.stubGlobal("fetch", fetchMock);
    render(<RoadmapPage />);
    await screen.findByText(/no sources yet/i);
    await userEvent.type(screen.getByLabelText("Source title"), "Bad link");
    await userEvent.type(screen.getByLabelText("Source URL"), "http://example.com/x");
    await userEvent.click(screen.getByRole("button", { name: "Save source" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/full https url/i);
    expect(
      fetchMock.mock.calls.some(([u, init]) => String(u).includes("/api/records/sources") && (init as RequestInit)?.method === "POST")
    ).toBe(false);
  });

  it("shows the API error when saving a source fails", async () => {
    vi.stubGlobal("fetch", makeFetch(freshState({ failSourcePost: true })));
    render(<RoadmapPage />);
    await screen.findByText(/no sources yet/i);
    await userEvent.type(screen.getByLabelText("Source title"), "DSA course");
    await userEvent.type(screen.getByLabelText("Source URL"), "https://example.com/dsa");
    await userEvent.click(screen.getByRole("button", { name: "Save source" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("server exploded");
  });

  it("creates a roadmap action from an owned source and renders provenance with a link", async () => {
    const source = makeSource(1, { title: "DSA course", url: "https://example.com/dsa" });
    const state = freshState({ sources: [source] });
    const fetchMock = makeFetch(state);
    vi.stubGlobal("fetch", fetchMock);
    render(<RoadmapPage />);
    await screen.findByText("DSA course");
    await userEvent.type(screen.getByLabelText("Action title"), "Finish problem set 1");
    await userEvent.click(screen.getByRole("button", { name: "Add action" }));
    expect(await screen.findByText("Finish problem set 1")).toBeInTheDocument();
    const postCall = fetchMock.mock.calls.find(
      ([u, init]) => String(u).includes("/api/records/roadmap") && (init as RequestInit)?.method === "POST"
    );
    expect(JSON.parse(String((postCall?.[1] as RequestInit).body))).toEqual({
      title: "Finish problem set 1",
      source_id: 1,
    });
    const openList = screen.getByRole("list", { name: "Open actions" });
    const link = within(openList).getByRole("link", { name: /dsa course/i });
    expect(link).toHaveAttribute("href", "https://example.com/dsa");
    expect(within(openList).getByText("User-supplied source")).toBeInTheDocument();
  });

  it("completes and undoes an action, updating the checklist summary both ways", async () => {
    const source = makeSource(1, { title: "DSA course" });
    const item = makeItem(1, source, { title: "Finish problem set 1" });
    const state = freshState({ sources: [source], items: [item] });
    const fetchMock = makeFetch(state);
    vi.stubGlobal("fetch", fetchMock);
    render(<RoadmapPage />);
    await screen.findByText("Finish problem set 1");
    expect(screen.getByText("0 of 1 actions completed")).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: 'Mark "Finish problem set 1" as completed' }));
    expect(await screen.findByText("1 of 1 actions completed")).toBeInTheDocument();
    expect(screen.getByRole("list", { name: "Completed actions" })).toBeInTheDocument();
    expect(screen.getByText(/completed 2026-12-06 12:00 utc/i)).toBeInTheDocument();
    const patchCalls = fetchMock.mock.calls.filter(
      ([u, init]) => String(u).includes("/api/records/roadmap/1") && (init as RequestInit)?.method === "PATCH"
    );
    expect(JSON.parse(String((patchCalls[0]?.[1] as RequestInit).body))).toEqual({ done: true });

    await userEvent.click(screen.getByRole("button", { name: 'Undo completion of "Finish problem set 1"' }));
    await waitFor(() => expect(screen.getByText("0 of 1 actions completed")).toBeInTheDocument());
    expect(screen.getByRole("list", { name: "Open actions" })).toBeInTheDocument();
    const lastPatch = fetchMock.mock.calls
      .filter(([u, init]) => String(u).includes("/api/records/roadmap/1") && (init as RequestInit)?.method === "PATCH")
      .at(-1);
    expect(JSON.parse(String((lastPatch?.[1] as RequestInit).body))).toEqual({ done: false });
  });

  it("renders incomplete actions first and completed afterward, with checklist-only wording", async () => {
    const source = makeSource(1, { title: "DSA course" });
    const state = freshState({
      sources: [source],
      items: [
        makeItem(1, source, { title: "Done action", done: 1, completed_at: "2026-12-06T12:00:00+00:00" }),
        makeItem(2, source, { title: "Open action" }),
      ],
    });
    vi.stubGlobal("fetch", makeFetch(state));
    render(<RoadmapPage />);
    await screen.findByText("Open action");
    expect(screen.getByText("1 of 2 actions completed")).toBeInTheDocument();
    expect(screen.getByText(/not a readiness score, hiring likelihood/i)).toBeInTheDocument();
    expect(screen.queryByText(/readiness score: \d/i)).not.toBeInTheDocument();
    const openList = screen.getByRole("list", { name: "Open actions" });
    const doneList = screen.getByRole("list", { name: "Completed actions" });
    expect(within(openList).getByText("Open action")).toBeInTheDocument();
    expect(within(doneList).getByText("Done action")).toBeInTheDocument();
  });

  it("requires two-step confirmation before deleting an action", async () => {
    const source = makeSource(1);
    const item = makeItem(1, source, { title: "Removable action" });
    const state = freshState({ sources: [source], items: [item] });
    const fetchMock = makeFetch(state);
    vi.stubGlobal("fetch", fetchMock);
    render(<RoadmapPage />);
    await screen.findByText("Removable action");
    await userEvent.click(screen.getByRole("button", { name: "Remove action Removable action" }));
    expect(screen.getByText("Removable action")).toBeInTheDocument(); // not deleted yet
    await userEvent.click(screen.getByRole("button", { name: "Confirm remove action Removable action" }));
    await waitFor(() => expect(screen.queryByText("Removable action")).not.toBeInTheDocument());
    expect(
      fetchMock.mock.calls.some(
        ([u, init]) => String(u).includes("/api/records/roadmap/1") && (init as RequestInit)?.method === "DELETE"
      )
    ).toBe(true);
  });
});
