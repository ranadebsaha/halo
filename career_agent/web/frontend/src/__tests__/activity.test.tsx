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

interface FeedEntry {
  id: string;
  kind: string;
  kind_label: string;
  title: string;
  detail: string;
  occurred_at: string;
  href: string;
  source_title: string | null;
  source_url: string | null;
}

interface FeedSuggestion {
  id: string;
  field: string;
  field_label: string;
  proposed_value: string;
  evidence: string;
  occurred_at: string;
  reason: string;
  source_title: string | null;
  source_url: string | null;
  origin: string;
}

interface Feed {
  entries: FeedEntry[];
  timeline_total: number;
  timeline_limit: number;
  by_kind: Record<string, number>;
  suggestions: FeedSuggestion[];
  suggestions_dismissed: number;
  suggestions_note: string;
  profile_reviewed_at: string | null;
  mock: boolean;
}

function makeFeed(entries: FeedEntry[] = [], suggestions: FeedSuggestion[] = []): Feed {
  return {
    entries,
    timeline_total: entries.length,
    timeline_limit: 200,
    by_kind: {},
    suggestions,
    suggestions_dismissed: 0,
    suggestions_note:
      "Suggestions are proposals derived from what you recorded as finished. Accepting one happens in the profile editor; nothing is added to your record automatically.",
    profile_reviewed_at: null,
    mock: true,
  };
}

const COMPLETED_ENTRY: FeedEntry = {
  id: "engagement-cs50x-introduction-completed",
  kind: "learning",
  kind_label: "Learning",
  title: "CS50x: Introduction to Computer Science",
  detail: "Completed · Harvard University (CS50)",
  occurred_at: "2026-12-12T05:00:00+00:00",
  href: "/actions",
  source_title: "CS50x — Harvard University official course site",
  source_url: "https://cs50.harvard.edu/x/",
};

const ROADMAP_ENTRY: FeedEntry = {
  id: "roadmap-4-completed",
  kind: "roadmap",
  kind_label: "Roadmap",
  title: "Finish DSA set",
  detail: "Roadmap action completed",
  occurred_at: "2026-12-11T09:30:00+00:00",
  href: "/roadmap",
  source_title: "DSA set",
  source_url: "https://example.com/dsa",
};

const SUGGESTION: FeedSuggestion = {
  id: "action-cs50x-introduction",
  field: "achievements",
  field_label: "Achievements",
  proposed_value: "CS50x: Introduction to Computer Science",
  evidence: "Completed in your tracked actions",
  occurred_at: "2026-12-12T05:00:00+00:00",
  reason: "You recorded this as finished in your tracked actions. Adding it to your profile is your decision — nothing here edits your record.",
  source_title: "CS50x — Harvard University official course site",
  source_url: "https://cs50.harvard.edu/x/",
  origin: "development_action",
};

function makeFetch(state: {
  apps: AppRec[];
  nextId: number;
  failGet?: boolean;
  feed?: Feed;
  failFeed?: boolean;
}) {
  return vi.fn((url: unknown, init?: RequestInit) => {
    const u = String(url);
    const method = init?.method ?? "GET";
    const json = (body: unknown, ok = true, status = 200) =>
      Promise.resolve({ ok, status, json: () => Promise.resolve(body) } as Response);

    if (u.includes("/api/activity/suggestions/") && method === "POST") {
      const id = decodeURIComponent(u.split("/api/activity/suggestions/")[1].split("/dismiss")[0]);
      if (state.feed) {
        state.feed.suggestions = state.feed.suggestions.filter((s) => s.id !== id);
        state.feed.suggestions_dismissed += 1;
      }
      return json({ suggestion_id: id, created_at: "now" }, true, 201);
    }
    if (u.includes("/api/activity") && method === "GET") {
      if (state.failFeed) return json({ detail: "feed unavailable" }, false, 500);
      return json(state.feed ?? makeFeed());
    }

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

  it("renders the derived career history newest-first with workflow and source links", async () => {
    vi.stubGlobal("fetch", makeFetch({ apps: [], nextId: 1, feed: makeFeed([COMPLETED_ENTRY, ROADMAP_ENTRY]) }));
    render(<ActivityTrackerPage />);
    const list = await screen.findByRole("list", { name: "Activity history list" });
    expect(list).toHaveTextContent("CS50x: Introduction to Computer Science");
    expect(list).toHaveTextContent("Finish DSA set");
    expect(list).toHaveTextContent("Learning");
    expect(list).toHaveTextContent("Roadmap");
    // UTC timestamp rendered verbatim, not locale-guessed
    expect(list).toHaveTextContent("2026-12-12 05:00 UTC");
    // the stored workflow and provenance links
    expect(screen.getAllByRole("link", { name: "Open the workflow" })[0]).toHaveAttribute("href", "/actions");
    expect(
      screen.getAllByRole("link", { name: "CS50x — Harvard University official course site" })[0]
    ).toHaveAttribute("href", "https://cs50.harvard.edu/x/");
    // the existing tracker still renders alongside the new cards
    expect(screen.getByText(/Nothing tracked yet/i)).toBeInTheDocument();
  });

  it("shows the empty history state when nothing is recorded", async () => {
    vi.stubGlobal("fetch", makeFetch({ apps: [], nextId: 1, feed: makeFeed() }));
    render(<ActivityTrackerPage />);
    expect(await screen.findByText(/No recorded history yet/)).toBeInTheDocument();
    expect(screen.getByText(/Nothing to suggest right now/)).toBeInTheDocument();
    expect(screen.getByText(/nothing is added to your record automatically/i)).toBeInTheDocument();
  });

  it("shows completed evidence as a reviewable suggestion and dismisses it", async () => {
    const state = { apps: [] as AppRec[], nextId: 1, feed: makeFeed([COMPLETED_ENTRY], [SUGGESTION]) };
    const fetchMock = makeFetch(state);
    vi.stubGlobal("fetch", fetchMock);
    render(<ActivityTrackerPage />);
    const suggestions = await screen.findByRole("list", { name: "Profile update suggestions list" });
    expect(suggestions).toHaveTextContent("Achievements");
    expect(suggestions).toHaveTextContent("CS50x: Introduction to Computer Science");
    expect(suggestions).toHaveTextContent("Completed in your tracked actions");
    // the user is sent to the profile editor; no endpoint applies the suggestion
    expect(screen.getByRole("link", { name: "Review in profile editor" })).toHaveAttribute("href", "/profile");

    await userEvent.click(screen.getByRole("button", { name: /Dismiss suggestion CS50x/ }));
    await waitFor(() =>
      expect(
        fetchMock.mock.calls.some(
          ([u, init]) =>
            String(u).includes("/api/activity/suggestions/action-cs50x-introduction/dismiss") &&
            (init as RequestInit)?.method === "POST"
        )
      ).toBe(true)
    );
    await waitFor(() =>
      expect(screen.queryByRole("list", { name: "Profile update suggestions list" })).toBeNull()
    );
    expect(screen.getByText(/1 dismissed/)).toBeInTheDocument();
  });

  it("keeps the application tracker working when the activity feed fails", async () => {
    vi.stubGlobal(
      "fetch",
      makeFetch({
        apps: [{ id: 3, title: "SWE", organization: "Acme", status: "applied", url: "", date: "", created_at: "now" }],
        nextId: 4,
        failFeed: true,
      })
    );
    render(<ActivityTrackerPage />);
    expect(await screen.findByRole("alert")).toHaveTextContent("feed unavailable");
    expect(screen.getByRole("list", { name: "Tracked applications list" })).toHaveTextContent("SWE");
  });
});
