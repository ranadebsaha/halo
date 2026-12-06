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
