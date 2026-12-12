import { render, screen } from "@testing-library/react";

import { beforeEach, describe, expect, it, vi } from "vitest";

import RouteGuard from "@/components/RouteGuard";

const mocks = vi.hoisted(() => ({
  replace: vi.fn(),
  pathname: "/dashboard",
}));

vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: mocks.replace }),
  usePathname: () => mocks.pathname,
}));

interface StubOptions {
  meStatus: number;
  stateStatus?: number;
  onboarding?: { version: number; step: string; status: "in_progress" | "completed"; completed_at: string | null };
}

function stubBackend({ meStatus, stateStatus = 200, onboarding }: StubOptions) {
  const state = onboarding ?? {
    version: 2,
    step: "resume",
    status: "in_progress" as const,
    completed_at: null,
    created_at: "2026-01-01T00:00:00+00:00",
    updated_at: "2026-01-01T00:00:00+00:00",
  };
  vi.stubGlobal(
    "fetch",
    vi.fn((url: unknown) => {
      const u = String(url);
      if (u.includes("/api/auth/me")) {
        return Promise.resolve({
          ok: meStatus === 200,
          status: meStatus,
          json: () =>
            Promise.resolve(meStatus === 200 ? { name: "Ada Lovelace", email: "ada@example.com" } : { detail: "no session" }),
        });
      }
      if (u.includes("/api/onboarding/state")) {
        return Promise.resolve({
          ok: stateStatus === 200,
          status: stateStatus,
          json: () => Promise.resolve(stateStatus === 200 ? state : { detail: "state unavailable" }),
        });
      }
      return Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve({ detail: "not found" }) });
    })
  );
}

const COMPLETED = { status: "completed" as const, completed_at: "2026-01-02T00:00:00+00:00" };

describe("RouteGuard (backend-verified, Task 14 guided entry)", () => {
  beforeEach(() => {
    window.localStorage.clear();
    mocks.replace.mockClear();
    mocks.pathname = "/dashboard";
  });

  it("shows an accessible loading state without protected content, then renders children for a completed user", async () => {
    stubBackend({ meStatus: 200, onboarding: { version: 2, step: "review", ...COMPLETED } });
    render(
      <RouteGuard>
        <div>secret workspace</div>
      </RouteGuard>
    );
    expect(screen.getByRole("status")).toHaveTextContent("Verifying session");
    expect(screen.queryByText("secret workspace")).not.toBeInTheDocument();

    expect(await screen.findByText("secret workspace")).toBeInTheDocument();
    expect(mocks.replace).not.toHaveBeenCalled();

    const calls = vi.mocked(fetch).mock.calls.map(([url]) => String(url));
    const meCall = vi.mocked(fetch).mock.calls.find(([url]) => String(url).includes("/api/auth/me"));
    expect(meCall?.[1]).toMatchObject({ credentials: "include" });
    expect(calls.some((u) => u.includes("/api/onboarding/state"))).toBe(true);
  });

  it("returning completed user enters /dashboard normally (no redirect)", async () => {
    mocks.pathname = "/dashboard";
    stubBackend({ meStatus: 200, onboarding: { version: 2, step: "review", ...COMPLETED } });
    render(
      <RouteGuard>
        <div>workspace</div>
      </RouteGuard>
    );
    await screen.findByText("workspace");
    expect(mocks.replace).not.toHaveBeenCalled();
  });

  it("first-time authenticated user on a workspace route is sent to the first incomplete setup route", async () => {
    mocks.pathname = "/dashboard";
    stubBackend({ meStatus: 200 });
    render(
      <RouteGuard>
        <div>secret workspace</div>
      </RouteGuard>
    );
    await vi.waitFor(() => expect(mocks.replace).toHaveBeenCalledWith("/onboarding"));
    expect(screen.queryByText("secret workspace")).not.toBeInTheDocument();
    expect(screen.getByRole("status")).toBeInTheDocument();
  });

  it("incomplete user resumes the stored step on refresh: setup route renders without a redirect loop", async () => {
    mocks.pathname = "/onboarding";
    stubBackend({ meStatus: 200 });
    render(
      <RouteGuard>
        <div>setup flow</div>
      </RouteGuard>
    );
    expect(await screen.findByText("setup flow")).toBeInTheDocument();
    expect(mocks.replace).not.toHaveBeenCalled();
  });

  it("redirects to /sign-in with next on 401 and never renders workspace content", async () => {
    mocks.pathname = "/guidance";
    stubBackend({ meStatus: 401 });
    render(
      <RouteGuard>
        <div>secret workspace</div>
      </RouteGuard>
    );
    await vi.waitFor(() => expect(mocks.replace).toHaveBeenCalledWith("/sign-in?next=%2Fguidance"));
    expect(screen.queryByText("secret workspace")).not.toBeInTheDocument();
    expect(screen.getByRole("status")).toBeInTheDocument();
  });

  it("does not grant access without a valid backend session, regardless of local state", async () => {
    mocks.pathname = "/guidance";
    stubBackend({ meStatus: 401 });
    window.localStorage.setItem("anything", "forged"); // local state must be irrelevant
    render(
      <RouteGuard>
        <div>secret workspace</div>
      </RouteGuard>
    );
    await vi.waitFor(() => expect(mocks.replace).toHaveBeenCalledWith("/sign-in?next=%2Fguidance"));
    expect(screen.queryByText("secret workspace")).not.toBeInTheDocument();
  });

  it("shows an honest alert when the onboarding state cannot be loaded, without protected content", async () => {
    stubBackend({ meStatus: 200, stateStatus: 500 });
    render(
      <RouteGuard>
        <div>secret workspace</div>
      </RouteGuard>
    );
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(screen.queryByText("secret workspace")).not.toBeInTheDocument();
    expect(mocks.replace).not.toHaveBeenCalledWith("/onboarding");
  });
});
