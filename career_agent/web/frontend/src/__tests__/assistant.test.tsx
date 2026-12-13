import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import AssistantRail from "@/components/AssistantRail";

const CONTEXT = {
  text: "Reviewed profile: Ada Lovelace. Career goal: Become a backend engineer.",
  sources: ["reviewed_profile", "goal"],
  chars: 68,
  max_chars: 1800,
  truncated: false,
  available: true,
  note: "Assembled for this request only from your persisted career map.",
};

function stubFetch(options: { failContext?: boolean; failChat?: boolean } = {}) {
  const calls: { url: string; method: string; body?: unknown }[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn((url: unknown, init?: RequestInit) => {
      const u = String(url);
      const method = init?.method ?? "GET";
      const body = typeof init?.body === "string" ? JSON.parse(init.body) : undefined;
      calls.push({ url: u, method, body });
      const json = (payload: unknown, ok = true, status = 200) =>
        Promise.resolve({ ok, status, json: () => Promise.resolve(payload) } as Response);

      if (u.includes("/api/assistant/context")) {
        if (options.failContext) return json({ detail: "context unavailable" }, false, 500);
        return json(CONTEXT);
      }
      if (u.includes("/api/assistant/chat")) {
        if (options.failChat) return json({ detail: "model endpoint unavailable" }, false, 502);
        return json({ reply: "Finish one practice problem, then review your gaps.", context: { ...CONTEXT, text: undefined }, mock: true });
      }
      return json({ detail: "not found" }, false, 404);
    })
  );
  return { calls };
}

describe("Assistant rail (Task 21)", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("stays collapsed until opened, then discloses the server-assembled context", async () => {
    stubFetch();
    render(<AssistantRail />);
    const toggle = screen.getByRole("button", { name: "Assistant" });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("complementary", { name: "Career assistant" })).not.toBeInTheDocument();

    await userEvent.click(toggle);
    // exactly one close control while open: the panel's own large button;
    // the black toggle pill is gone instead of duplicating it
    expect(screen.queryByRole("button", { name: "Close assistant" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Close" })).toBeInTheDocument();
    const panel = screen.getByRole("complementary", { name: "Career assistant" });
    expect(panel).toHaveTextContent("Context used");
    // sources are named, not summarised as "profile data"
    await waitFor(() => expect(panel).toHaveTextContent("Reviewed profile"));
    expect(panel).toHaveTextContent("Career goal");
    expect(panel).toHaveTextContent("68 characters");
    // honest about memory
    expect(panel).toHaveTextContent(/This conversation lives on this page only/);
    expect(screen.getByLabelText("Your message")).toBeInTheDocument();
  });

  it("sends only the conversation and renders the reply", async () => {
    const { calls } = stubFetch();
    render(<AssistantRail />);
    await userEvent.click(screen.getByRole("button", { name: "Assistant" }));
    await userEvent.type(screen.getByLabelText("Your message"), "What should I do this week?");
    await userEvent.click(screen.getByRole("button", { name: /Send/ }));

    await waitFor(() =>
      expect(screen.getByRole("list", { name: "Assistant conversation" })).toHaveTextContent(
        "Finish one practice problem, then review your gaps."
      )
    );
    const chatCall = calls.find((call) => call.url.includes("/api/assistant/chat"));
    expect(chatCall?.method).toBe("POST");
    // the browser contributes the conversation only: no source context, no identity
    expect(chatCall?.body).toEqual({ messages: [{ role: "user", content: "What should I do this week?" }] });
    expect(screen.getByRole("list", { name: "Assistant conversation" })).toHaveTextContent("You");
  });

  it("closes from the panel's single close button", async () => {
    stubFetch();
    render(<AssistantRail />);
    await userEvent.click(screen.getByRole("button", { name: "Assistant" }));
    const panel = screen.getByRole("complementary", { name: "Career assistant" });
    expect(panel).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Close" }));
    expect(screen.queryByRole("complementary", { name: "Career assistant" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Assistant" })).toHaveAttribute("aria-expanded", "false");
  });

  it("shows the failure without inventing an answer", async () => {
    stubFetch({ failChat: true });
    render(<AssistantRail />);
    await userEvent.click(screen.getByRole("button", { name: "Assistant" }));
    await userEvent.type(screen.getByLabelText("Your message"), "Hello");
    await userEvent.click(screen.getByRole("button", { name: /Send/ }));
    expect(await screen.findByRole("alert")).toHaveTextContent("model endpoint unavailable");
    expect(screen.queryByText(/Finish one practice problem/)).not.toBeInTheDocument();
  });

  it("closes on Escape and returns focus to the toggle", async () => {
    stubFetch();
    render(<AssistantRail />);
    const toggle = screen.getByRole("button", { name: "Assistant" });
    await userEvent.click(toggle);
    expect(screen.getByRole("complementary", { name: "Career assistant" })).toBeInTheDocument();
    await userEvent.keyboard("{Escape}");
    expect(screen.queryByRole("complementary", { name: "Career assistant" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Assistant" })).toHaveFocus();
  });

  it("says when no profile evidence is on record yet", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn((url: unknown) => {
        if (String(url).includes("/api/assistant/context")) {
          return Promise.resolve({
            ok: true,
            status: 200,
            json: () =>
              Promise.resolve({
                ...CONTEXT,
                text: "No reviewed profile, goal, or diagnostic evidence is on record for this user.",
                sources: ["next_action"],
                available: false,
              }),
          } as Response);
        }
        return Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve({ detail: "nope" }) } as Response);
      })
    );
    render(<AssistantRail />);
    await userEvent.click(screen.getByRole("button", { name: "Assistant" }));
    const panel = screen.getByRole("complementary", { name: "Career assistant" });
    await waitFor(() => expect(panel).toHaveTextContent("Next recorded action"));
    expect(panel).toHaveTextContent(/This conversation lives on this page only/);
  });
});
