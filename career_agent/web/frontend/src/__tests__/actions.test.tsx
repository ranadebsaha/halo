import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import RecommendedActionsPage from "@/app/(workspace)/actions/page";

const COURSE = {
  id: "cs50x-introduction",
  action_type: "course",
  action_type_label: "Course",
  title: "CS50x: Introduction to Computer Science",
  publisher: "Harvard University (CS50)",
  source_title: "CS50x — Harvard University official course site",
  url: "https://cs50.harvard.edu/x/",
  expected_outcome: "Working command of algorithms and data structures with graded problem sets.",
  gap: "technical_depth",
  gap_reason: "A depth gap is addressed by a structured course whose assessments produce demonstrable work.",
  language: "English",
  difficulty: "beginner" as const,
  duration_minutes: 12000,
  duration_note: "Estimated for the whole course path.",
  mode: "online" as const,
  location: null,
  location_note: null,
  done_state: "completed",
  engagement_states: [
    { value: "saved", label: "Saved" },
    { value: "in_progress", label: "In progress" },
    { value: "completed", label: "Completed" },
  ],
  engagement: null,
};

const EVENT = {
  id: "toastmasters-club-meeting",
  action_type: "event",
  action_type_label: "Event",
  title: "Attend a Toastmasters club meeting",
  publisher: "Toastmasters International",
  source_title: "Toastmasters International — official find-a-club directory",
  url: "https://www.toastmasters.org/find-a-club",
  expected_outcome: "One attended speaking session, in person, with a short note on what you practised.",
  gap: "communication",
  gap_reason: "A communication gap needs a live audience; the publisher's own directory gives you the venue.",
  language: "English",
  difficulty: "beginner" as const,
  duration_minutes: 90,
  duration_note: "A typical club meeting runs 60–90 minutes.",
  mode: "in-person" as const,
  location: null,
  location_note: "Distance unknown — this event is in person and has no recorded venue.",
  done_state: "attended",
  engagement_states: [
    { value: "saved", label: "Saved" },
    { value: "attending", label: "Attending" },
    { value: "attended", label: "Attended" },
  ],
  engagement: null,
};

function catalog(actions = [COURSE, EVENT]) {
  return {
    actions,
    filters: {
      action_types: [
        {
          value: "course",
          label: "Course",
          engagements: [
            { value: "saved", label: "Saved" },
            { value: "in_progress", label: "In progress" },
            { value: "completed", label: "Completed" },
          ],
        },
        {
          value: "event",
          label: "Event",
          engagements: [
            { value: "saved", label: "Saved" },
            { value: "attending", label: "Attending" },
            { value: "attended", label: "Attended" },
          ],
        },
      ],
      difficulties: ["beginner", "intermediate", "advanced"],
      languages: ["English"],
      modes: ["online", "in-person"],
      max_duration_minutes: { min: 19, max: 12000 },
    },
    applied_filters: {
      action_type: null,
      difficulty: null,
      language: null,
      mode: null,
      max_duration_minutes: null,
    },
    engagement_states: [
      { value: "saved", label: "Saved" },
      { value: "in_progress", label: "In progress" },
      { value: "completed", label: "Completed" },
      { value: "attending", label: "Attending" },
      { value: "attended", label: "Attended" },
      { value: "participating", label: "Participating" },
      { value: "participated", label: "Participated" },
    ],
    summary: {
      catalog_total: actions.length,
      filtered_total: actions.length,
      engaged_total: 0,
      engaged_by_state: {},
      note: "Engagement states are your own tracked records — not a readiness score or hiring likelihood.",
    },
    discovery: {
      available: false,
      reason:
        "Live discovery is not enabled: no collection provider, per-run budget, provenance review, or terms approval is on record.",
    },
    mock: true,
  };
}

interface StubOptions {
  failCatalog?: boolean;
  failEngage?: boolean;
}

function stubFetch(options: StubOptions = {}) {
  const calls: { url: string; method: string; body?: unknown }[] = [];
  let engaged: unknown[] = [];

  vi.stubGlobal(
    "fetch",
    vi.fn((url: unknown, init?: RequestInit) => {
      const u = String(url);
      const method = init?.method ?? "GET";
      const body = typeof init?.body === "string" ? JSON.parse(init.body) : undefined;
      calls.push({ url: u, method, body });

      if (u.includes("/api/development/actions/engaged")) {
        return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve({ actions: engaged, mock: true }) } as Response);
      }
      if (u.includes("/engagement")) {
        if (options.failEngage) {
          return Promise.resolve({
            ok: false,
            status: 422,
            json: () => Promise.resolve({ detail: "state 'completed' is not offered by action type 'event'" }),
          } as Response);
        }
        const actionId = u.split("/actions/")[1].split("/engagement")[0];
        if (method === "DELETE") {
          engaged = [];
          return Promise.resolve({ ok: true, status: 204, json: () => Promise.resolve({}) } as Response);
        }
        const base = [COURSE, EVENT].find((item) => item.id === actionId)!;
        const updated = {
          ...base,
          engagement: {
            action_id: actionId,
            action_type: base.action_type,
            state: body.state,
            state_label: body.state,
            done: body.state === base.done_state,
            note: "",
            created_at: "2026-12-09T10:00:00Z",
            updated_at: "2026-12-09T10:00:00Z",
          },
        };
        engaged = [{ ...updated.engagement, action: updated, unavailable_reason: null }];
        return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(updated) } as Response);
      }
      if (u.includes("/api/development/actions")) {
        if (options.failCatalog) {
          return Promise.resolve({
            ok: false,
            status: 500,
            json: () => Promise.resolve({ detail: "catalog unavailable" }),
          } as Response);
        }
        return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(catalog()) } as Response);
      }
      return Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve({ detail: "not found" }) } as Response);
    })
  );

  return { calls };
}

describe("Recommended actions (Task 19)", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("shows loading, then every action with provenance, outcome, gap explanation, and the fixture disclosure", async () => {
    stubFetch();
    render(<RecommendedActionsPage />);
    expect(screen.getByRole("status")).toHaveTextContent(/loading/i);

    const list = await screen.findByRole("list", { name: "Action catalog list" });
    expect(await screen.findByText("CS50x: Introduction to Computer Science")).toBeInTheDocument();
    expect(screen.getByText("Attend a Toastmasters club meeting")).toBeInTheDocument();

    // canonical provenance and a direct actionable link
    expect(screen.getByText(/Harvard University \(CS50\)/)).toBeInTheDocument();
    expect(screen.getAllByRole("link", { name: /Open the source/ })[0].closest("a")).toHaveAttribute(
      "href",
      "https://cs50.harvard.edu/x/"
    );
    // expected outcome and the gap-to-recommendation explanation
    expect(screen.getByText(/Working command of algorithms/)).toBeInTheDocument();
    expect(screen.getAllByText(/Why this action:/).length).toBe(2);
    // filter facets rendered as controls
    expect(screen.getByLabelText("Action type")).toBeInTheDocument();
    expect(screen.getByLabelText("Difficulty")).toBeInTheDocument();
    expect(screen.getByLabelText("Language")).toBeInTheDocument();
    expect(screen.getByLabelText("Mode")).toBeInTheDocument();
    expect(screen.getByLabelText("Estimated effort")).toBeInTheDocument();
    // in-person item says distance is unknown instead of estimating it
    expect(screen.getByText(/Distance unknown/)).toBeInTheDocument();
    // the fixture disclosure is always visible
    expect(screen.getByText(/Live discovery is not enabled/)).toBeInTheDocument();
    expect(screen.getByText(/not a readiness score/)).toBeInTheDocument();
    expect(list).toBeInTheDocument();
  });

  it("sends the chosen filters as query parameters and clears them again", async () => {
    const { calls } = stubFetch();
    render(<RecommendedActionsPage />);
    await screen.findByText("CS50x: Introduction to Computer Science");

    await userEvent.selectOptions(screen.getByLabelText("Action type"), "course");
    await waitFor(() =>
      expect(calls.some((call) => call.url.includes("/api/development/actions?") && call.url.includes("action_type=course"))).toBe(true)
    );

    await userEvent.selectOptions(screen.getByLabelText("Estimated effort"), "60");
    await waitFor(() =>
      expect(
        calls.some((call) => call.url.includes("max_duration_minutes=60") && call.url.includes("action_type=course"))
      ).toBe(true)
    );

    await userEvent.click(screen.getByRole("button", { name: "Clear filters" }));
    await waitFor(() => expect(screen.getByLabelText("Action type")).toHaveValue(""));
    expect(screen.getByLabelText("Estimated effort")).toHaveValue("");
    await waitFor(() => expect(calls.some((call) => call.url.endsWith("/api/development/actions"))).toBe(true));
  });

  it("saves progress states with the action's own vocabulary and lists the tracked action", async () => {
    const { calls } = stubFetch();
    render(<RecommendedActionsPage />);
    await screen.findByText("CS50x: Introduction to Computer Science");

    await userEvent.click(screen.getByRole("button", { name: "Completed: CS50x: Introduction to Computer Science" }));
    await waitFor(() =>
      expect(
        calls.some(
          (call) =>
            call.method === "PUT" &&
            call.url.includes("/api/development/actions/cs50x-introduction/engagement") &&
            JSON.stringify(call.body) === JSON.stringify({ state: "completed" })
        )
      ).toBe(true)
    );
    // the tracked list now names the action; the pressed state reflects the record
    await waitFor(() =>
      expect(screen.getByRole("list", { name: "Tracked actions list" })).toHaveTextContent(
        "CS50x: Introduction to Computer Science"
      )
    );
    expect(
      screen.getByRole("button", { name: "Completed: CS50x: Introduction to Computer Science" })
    ).toHaveAttribute("aria-pressed", "true");

    // event actions offer attend states, not "completed"
    await userEvent.click(screen.getByRole("button", { name: "Attended: Attend a Toastmasters club meeting" }));
    await waitFor(() =>
      expect(
        calls.some(
          (call) =>
            call.method === "PUT" &&
            call.url.includes("/api/development/actions/toastmasters-club-meeting/engagement") &&
            JSON.stringify(call.body) === JSON.stringify({ state: "attended" })
        )
      ).toBe(true)
    );

    // clearing sends a DELETE for that action
    const clearButtons = await screen.findAllByRole("button", { name: /Clear tracked state for/ });
    await userEvent.click(clearButtons[0]);
    await waitFor(() => expect(calls.some((call) => call.method === "DELETE")).toBe(true));
  });

  it("surfaces a rejected state as an accessible error instead of pretending it saved", async () => {
    stubFetch({ failEngage: true });
    render(<RecommendedActionsPage />);
    await screen.findByText("Attend a Toastmasters club meeting");
    await userEvent.click(screen.getByRole("button", { name: "Attended: Attend a Toastmasters club meeting" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/not offered by action type 'event'/);
  });

  it("shows an accessible error state when the catalog fails to load", async () => {
    stubFetch({ failCatalog: true });
    render(<RecommendedActionsPage />);
    expect(await screen.findByRole("alert")).toHaveTextContent("catalog unavailable");
  });
});
