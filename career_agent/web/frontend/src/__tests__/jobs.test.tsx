import { fireEvent, render, screen, within } from "@testing-library/react";

import { beforeEach, describe, expect, it, vi } from "vitest";

import JobsPage from "@/app/(workspace)/jobs/page";

const RESULT = {
  gaps: [{ skill: "DSA", evidence: "The JD requires DSA; the resume does not evidence it." }],
  resources: ["Practice source: https://practice.example.com/dsa"],
  mock: true,
};

function okJson(body: unknown) {
  return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(body) } as Response);
}

function fillForm() {
  fireEvent.change(screen.getByLabelText("Resume text"), { target: { value: "Final-year CSE; Python, SQL." } });
  fireEvent.change(screen.getByLabelText("Target role"), { target: { value: "Graduate SWE" } });
  fireEvent.change(screen.getByLabelText("Job descriptions"), { target: { value: "JD one: DSA.\n\nJD two: Git workflows." } });
  fireEvent.change(screen.getByLabelText("Source context"), { target: { value: "Context: https://practice.example.com/dsa" } });
}

describe("Job Match page", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("shows the empty results state and keeps submit disabled until every field is filled", () => {
    vi.stubGlobal("fetch", vi.fn(() => okJson({})));
    render(<JobsPage />);
    expect(screen.getByText("Results appear here.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Match jobs" })).toBeDisabled();
  });

  it("submits the split job descriptions with credentials and renders gaps plus supplied resources", async () => {
    const fetchMock = vi.fn((_url: unknown, _init?: RequestInit) => okJson(RESULT));
    vi.stubGlobal("fetch", fetchMock);
    render(<JobsPage />);
    fillForm();
    const button = screen.getByRole("button", { name: "Match jobs" });
    expect(button).toBeEnabled();
    fireEvent.click(button);

    const results = await screen.findByLabelText("Match results");
    expect(within(results).getByText("DSA")).toBeInTheDocument();
    expect(within(results).getByText(/JD requires DSA/)).toBeInTheDocument();
    expect(within(results).getByText(/practice\.example\.com\/dsa/)).toBeInTheDocument();

    const call = fetchMock.mock.calls.find(([u]) => String(u).includes("/api/jobs/match"));
    expect(call).toBeDefined();
    expect(call?.[1]).toMatchObject({ method: "POST", credentials: "include" });
    const body = JSON.parse(String(call?.[1]?.body));
    expect(body).toMatchObject({
      resume_text: "Final-year CSE; Python, SQL.",
      target_role: "Graduate SWE",
      source_context: "Context: https://practice.example.com/dsa",
    });
    expect(body.job_descriptions).toEqual(["JD one: DSA.", "JD two: Git workflows."]);
  });

  it("shows the backend error detail in an alert and never fabricates results", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(() =>
        Promise.resolve({
          ok: false,
          status: 502,
          json: () => Promise.resolve({ detail: "Private model request failed: endpoint unreachable" }),
        } as Response)
      )
    );
    render(<JobsPage />);
    fillForm();
    fireEvent.click(screen.getByRole("button", { name: "Match jobs" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Private model request failed: endpoint unreachable");
    expect(screen.getByText("Results appear here.")).toBeInTheDocument();
    expect(screen.queryByText("DSA")).not.toBeInTheDocument();
  });
});
