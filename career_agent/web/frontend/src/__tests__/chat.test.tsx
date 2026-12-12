import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import GuidancePage from "@/app/(workspace)/guidance/page";

const MOCK_REPLY = "Mock guidance: target the roles in the supplied context.";

describe("GuidancePage chat", () => {
  beforeEach(() => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        json: () =>
          Promise.resolve({ task: "career-guidance", reply: MOCK_REPLY, mock: true }),
      })
    );
  });

  it("sends the request and renders the assistant reply in the chat output", async () => {
    render(<GuidancePage />);
    fireEvent.change(screen.getByLabelText("Source context"), {
      target: { value: "JD requires DSA; playlist supplied." },
    });
    fireEvent.change(screen.getByLabelText("Your request"), {
      target: { value: "How do I prepare?" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Generate" }));

    expect(await screen.findByText(MOCK_REPLY)).toBeInTheDocument();
    const output = screen.getByLabelText("Chat output");
    expect(output).toHaveTextContent("You");
    expect(output).toHaveTextContent("Agent");

    expect(vi.mocked(fetch)).toHaveBeenCalledWith(
      expect.stringContaining("/api/chat"),
      expect.objectContaining({ method: "POST" })
    );
    const sentBody = JSON.parse(vi.mocked(fetch).mock.calls[0][1]?.body as string);
    expect(sentBody.task).toBe("career-guidance");
    expect(sentBody.source_context).toContain("DSA");
    expect(sentBody.messages.at(-1).content).toBe("How do I prepare?");
  });

  it("keeps the submit button disabled until request and source context are filled", () => {
    render(<GuidancePage />);
    expect(screen.getByRole("button", { name: "Generate" })).toBeDisabled();
  });

  it("shows the backend error detail in an alert and keeps the conversation empty on failure", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: false,
        status: 502,
        json: () => Promise.resolve({ detail: "Mock mode is disabled and the private endpoint is not configured" }),
      })
    );
    render(<GuidancePage />);
    fireEvent.change(screen.getByLabelText("Source context"), { target: { value: "JD requires DSA." } });
    fireEvent.change(screen.getByLabelText("Your request"), { target: { value: "How do I prepare?" } });
    fireEvent.click(screen.getByRole("button", { name: "Generate" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("private endpoint is not configured");
    expect(screen.getByText("No messages yet.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Generate" })).toBeEnabled();
  });
});
