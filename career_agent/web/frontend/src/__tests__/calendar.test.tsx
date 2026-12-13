import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import CalendarPage from "@/app/(workspace)/calendar/page";

interface EventRec {
  id: number;
  title: string;
  start: string;
  end: string;
  location: string;
  url: string;
  reminder_minutes: number;
  source_id: number | null;
  source_title: string | null;
  source_url: string | null;
  created_at: string;
}

function makeFetch(state: { events: EventRec[]; nextId: number; sources: unknown[] }) {
  return vi.fn((url: unknown, init?: RequestInit) => {
    const u = String(url);
    const method = init?.method ?? "GET";
    const json = (body: unknown, ok = true, status = 200) =>
      Promise.resolve({ ok, status, json: () => Promise.resolve(body) } as Response);

    if (u.includes("/api/records/sources") && method === "GET") return json(state.sources);
    if (u.includes("/api/records/events/") && method === "DELETE") {
      const id = Number(u.split("/api/records/events/")[1]);
      state.events = state.events.filter((e) => e.id !== id);
      return Promise.resolve({ ok: true, status: 204, json: () => Promise.resolve({}) } as Response);
    }
    if (u.includes("/api/records/events") && method === "GET") return json(state.events);
    if (u.includes("/api/records/events") && method === "POST") {
      const body = JSON.parse(String(init?.body)) as Omit<EventRec, "id" | "created_at" | "source_title" | "source_url">;
      const rec: EventRec = {
        ...body,
        source_title: null,
        source_url: null,
        id: state.nextId++,
        created_at: "now",
      };
      state.events.push(rec);
      return json(rec, true, 201);
    }
    if (u.includes("/api/calendar") && method === "POST") {
      const body = JSON.parse(String(init?.body)) as { event: EventRec; source_context: string };
      const query = new URLSearchParams(body.event as unknown as Record<string, string>).toString();
      return json({ event: body.event, ics_url: `/api/calendar/ics?${query}`, mock: true });
    }
    return json({ detail: "not found" }, false, 404);
  });
}

async function fillAndSubmit() {
  // The form lives in a modal now: the calendar itself is what the page shows first.
  await userEvent.click(await screen.findByRole("button", { name: "Add event" }));
  expect(screen.getByRole("dialog", { name: "Add event" })).toBeInTheDocument();
  await userEvent.type(await screen.findByLabelText("Title"), "Team Check-in");
  await userEvent.type(screen.getByLabelText("Start"), "2026-12-13T09:00");
  await userEvent.type(screen.getByLabelText("End"), "2026-12-13T10:00");
  await userEvent.type(screen.getByLabelText("Source context"), "Hackathon mail in context.");
  await userEvent.click(screen.getByRole("button", { name: "Build calendar payload" }));
}

describe("CalendarPage (Task 10 editor + saved events)", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("shows the JSON payload of the entered event and a .ics download action after submit", async () => {
    const fetchMock = makeFetch({ events: [], nextId: 1, sources: [] });
    vi.stubGlobal("fetch", fetchMock);
    render(<CalendarPage />);
    await fillAndSubmit();

    const download = await screen.findByRole("link", { name: "Download .ics" });
    expect(download).toHaveAttribute("href", expect.stringContaining("/api/calendar/ics"));
    expect(download).toHaveAttribute("download", "rds-career-atlas-event.ics");
    // the payload is the candidate's own validated event, echoed back
    expect(screen.getByLabelText("Calendar payload")).toHaveTextContent("Team Check-in");

    const postCall = fetchMock.mock.calls.find(
      ([u, init]) => String(u).includes("/api/calendar") && (init as RequestInit)?.method === "POST"
    );
    const sentBody = JSON.parse(String((postCall?.[1] as RequestInit).body));
    expect(sentBody.event.title).toBe("Team Check-in");
    expect(sentBody.source_context).toContain("Hackathon");
  });

  it("saves the built payload as a workspace event and lists it with a per-event .ics link", async () => {
    const state = { events: [] as EventRec[], nextId: 1, sources: [] };
    const fetchMock = makeFetch(state);
    vi.stubGlobal("fetch", fetchMock);
    render(<CalendarPage />);
    await fillAndSubmit();
    await userEvent.click(await screen.findByRole("button", { name: "Save event to workspace" }));
    expect(await screen.findByText("Event saved")).toBeInTheDocument();
    expect(screen.getByRole("list", { name: "Saved events list" })).toHaveTextContent("Team Check-in");
    const postCall = fetchMock.mock.calls.find(
      ([u, init]) => String(u).includes("/api/records/events") && (init as RequestInit)?.method === "POST"
    );
    expect(JSON.parse(String((postCall?.[1] as RequestInit).body))).toMatchObject({
      title: "Team Check-in",
      start: "2026-12-13T09:00",
      source_id: null,
    });
    expect(postCall?.[1]).toMatchObject({ credentials: "include" });
    const icsLink = screen.getByRole("link", { name: ".ics" });
    expect(icsLink).toHaveAttribute("href", expect.stringContaining("/api/calendar/ics"));
  });

  it("requires two-step confirmation before deleting a saved event", async () => {
    const state = {
      events: [
        {
          id: 5,
          title: "Info session",
          start: "2026-12-12T17:00",
          end: "2026-12-12T18:00",
          location: "Online",
          url: "",
          reminder_minutes: 1440,
          source_id: null,
          source_title: null,
          source_url: null,
          created_at: "now",
        },
      ] as EventRec[],
      nextId: 6,
      sources: [],
    };
    const fetchMock = makeFetch(state);
    vi.stubGlobal("fetch", fetchMock);
    render(<CalendarPage />);
    await screen.findByText("Info session");
    await userEvent.click(screen.getByRole("button", { name: "Remove event Info session" }));
    expect(screen.getByText("Info session")).toBeInTheDocument(); // not deleted yet
    await userEvent.click(screen.getByRole("button", { name: "Confirm remove event Info session" }));
    await waitFor(() => expect(screen.queryByText("Info session")).not.toBeInTheDocument());
    expect(
      fetchMock.mock.calls.some(
        ([u, init]) => String(u).includes("/api/records/events/5") && (init as RequestInit)?.method === "DELETE"
      )
    ).toBe(true);
  });

  it("shows the empty saved-events state when nothing is saved", async () => {
    vi.stubGlobal("fetch", makeFetch({ events: [], nextId: 1, sources: [] }));
    render(<CalendarPage />);
    expect(await screen.findByText(/no events saved yet/i)).toBeInTheDocument();
  });
});

interface GridCell {
  date: string;
  day: number;
  in_month: boolean;
}

function makeGrid(): GridCell[] {
  const cells: GridCell[] = [];
  for (let day = 1; day <= 31; day += 1) {
    cells.push({ date: `2026-12-${String(day).padStart(2, "0")}`, day, in_month: true });
  }
  for (let day = 1; day <= 11; day += 1) {
    cells.push({ date: `2027-01-${String(day).padStart(2, "0")}`, day, in_month: false });
  }
  return cells;
}

const WORKSPACE_EVENT = {
  kind: "event" as const,
  id: 5,
  title: "Info session",
  start: "2026-12-12T17:00",
  end: "2026-12-12T18:00",
  day: "2026-12-12",
  location: "Online",
  source_title: "Info session page",
  source_url: "https://example.com/info",
};

function makeWorkspace(overrides: Record<string, unknown> = {}) {
  return {
    month: {
      value: "2026-12",
      label: "December 2026",
      days_in_month: 31,
      grid: makeGrid(),
      previous: "2026-11",
      next: "2027-01",
    },
    months: ["2026-12"],
    events_in_month: [WORKSPACE_EVENT],
    agenda: [WORKSPACE_EVENT],
    learning_plans: [
      {
        kind: "roadmap" as const,
        id: 7,
        title: "Finish DSA set",
        state: "open",
        state_label: "Open roadmap action",
        href: "/roadmap",
        source_title: "DSA set",
        source_url: "https://example.com/dsa",
        due: null,
        note: "No due date recorded.",
      },
    ],
    history: [
      {
        kind: "roadmap_completion" as const,
        id: "roadmap-3",
        title: "Ship a small API",
        detail: "Roadmap action completed",
        occurred_at: "2026-12-10T09:00:00+00:00",
        href: "/roadmap",
        source_title: null,
        source_url: null,
      },
    ],
    unscheduled: [],
    counts: {
      events_total: 1,
      events_in_month: 1,
      upcoming: 1,
      learning_plans: 1,
      history: 1,
      unscheduled: 0,
    },
    notes: {
      clock: "Upcoming and past are split against the current UTC time.",
      dates: "Only dates you recorded are shown. Actions without a recorded date are listed as plans, never given a deadline.",
      sync: "Google Calendar sync is not connected. Downloading an .ics file is the only export.",
    },
    mock: true,
    ...overrides,
  };
}

function makeWorkspaceFetch(options: { failWorkspace?: boolean; workspace?: ReturnType<typeof makeWorkspace> } = {}) {
  const calls: { url: string; method: string }[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn((url: unknown, init?: RequestInit) => {
      const u = String(url);
      const method = init?.method ?? "GET";
      calls.push({ url: u, method });
      const json = (body: unknown, ok = true, status = 200) =>
        Promise.resolve({ ok, status, json: () => Promise.resolve(body) } as Response);
      if (u.includes("/api/calendar/workspace")) {
        if (options.failWorkspace) return json({ detail: "workspace unavailable" }, false, 500);
        return json(options.workspace ?? makeWorkspace());
      }
      if (u.includes("/api/records/sources")) return json([]);
      if (u.includes("/api/records/events")) return json([]);
      return json({ detail: "not found" }, false, 404);
    })
  );
  return { calls };
}

describe("Calendar workspace (Task 23)", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders the month grid with the recorded event on its own day and the honest notes", async () => {
    makeWorkspaceFetch();
    render(<CalendarPage />);
    const table = await screen.findByRole("table", { name: "December 2026 calendar" });
    expect(table).toHaveTextContent("Mon");
    expect(table).toHaveTextContent("Sun");
    expect(table).toHaveTextContent("Info session");
    expect(screen.getByLabelText("Displayed month")).toHaveTextContent("December 2026");
    expect(screen.getByText("1 in this month")).toBeInTheDocument();
    // recorded dates only, no invented deadline, and no sync claim
    expect(screen.getByText(/never given a deadline/i)).toBeInTheDocument();
    expect(screen.getByText(/Google Calendar sync is not connected/i)).toBeInTheDocument();
  });

  it("switches between month, agenda, and history views with aria-pressed toggles", async () => {
    makeWorkspaceFetch();
    render(<CalendarPage />);
    await screen.findByRole("table", { name: "December 2026 calendar" });

    const agendaToggle = screen.getByRole("button", { name: "Agenda" });
    expect(agendaToggle).toHaveAttribute("aria-pressed", "false");
    await userEvent.click(agendaToggle);
    expect(agendaToggle).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("list", { name: "Agenda events" })).toHaveTextContent("Info session");
    expect(screen.queryByRole("table", { name: "December 2026 calendar" })).not.toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "History" }));
    const history = screen.getByRole("list", { name: "Completion history" });
    expect(history).toHaveTextContent("Ship a small API");
    expect(history).toHaveTextContent("2026-12-10");
    expect(history).toHaveTextContent("Roadmap");

    await userEvent.click(screen.getByRole("button", { name: "Month" }));
    expect(await screen.findByRole("table", { name: "December 2026 calendar" })).toBeInTheDocument();
  });

  it("navigates months with previous, next, and the recorded-month jump", async () => {
    const { calls } = makeWorkspaceFetch();
    render(<CalendarPage />);
    await screen.findByRole("table", { name: "December 2026 calendar" });

    await userEvent.click(screen.getByRole("button", { name: "Next month" }));
    await waitFor(() => expect(calls.some((call) => call.url.includes("month=2027-01"))).toBe(true));

    await userEvent.click(screen.getByRole("button", { name: "Previous month" }));
    await waitFor(() => expect(calls.filter((call) => call.url.includes("workspace")).length).toBeGreaterThanOrEqual(3));

    await userEvent.selectOptions(screen.getByLabelText("Jump to a recorded month"), "2026-12");
    await waitFor(() => expect(calls.some((call) => call.url.includes("month=2026-12"))).toBe(true));
  });

  it("lists open learning plans with an explicit no-due-date note and their source", async () => {
    makeWorkspaceFetch();
    render(<CalendarPage />);
    const plans = await screen.findByRole("list", { name: "Learning plans list" });
    expect(plans).toHaveTextContent("Finish DSA set");
    expect(plans).toHaveTextContent("Open roadmap action");
    expect(plans).toHaveTextContent("No due date recorded.");
    expect(screen.getByRole("link", { name: /DSA set/ })).toHaveAttribute("href", "https://example.com/dsa");
    expect(screen.getByRole("link", { name: "Open" })).toHaveAttribute("href", "/roadmap");
  });

  it("reports events it cannot place on a day instead of guessing", async () => {
    makeWorkspaceFetch({
      workspace: makeWorkspace({
        events_in_month: [],
        agenda: [],
        unscheduled: [
          {
            kind: "event",
            id: 9,
            title: "Vague meetup",
            start: "sometime in spring",
            end: "later",
            note: "The stored start time could not be read as an ISO date, so this event is not placed on a day.",
          },
        ],
      }),
    });
    render(<CalendarPage />);
    expect(await screen.findByText(/could not be read as an ISO date/)).toBeInTheDocument();
  });

  it("keeps the calendar visible and the editor reachable in a modal when the workspace read fails", async () => {
    makeWorkspaceFetch({ failWorkspace: true });
    render(<CalendarPage />);
    expect(await screen.findByRole("alert")).toHaveTextContent("workspace unavailable");
    // the editor is not on the page itself — it opens from Add event
    expect(screen.queryByLabelText("Title")).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Add event" }));
    expect(screen.getByLabelText("Title")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Build calendar payload" })).toBeInTheDocument();
    // and the modal closes again
    await userEvent.click(screen.getByRole("button", { name: "Close" }));
    expect(screen.queryByRole("dialog", { name: "Add event" })).not.toBeInTheDocument();
  });

  it("shows the calendar before any form when the page opens", async () => {
    makeWorkspaceFetch();
    render(<CalendarPage />);
    expect(await screen.findByRole("table", { name: "December 2026 calendar" })).toBeInTheDocument();
    expect(screen.queryByLabelText("Title")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Add event" })).toBeInTheDocument();
  });
});
