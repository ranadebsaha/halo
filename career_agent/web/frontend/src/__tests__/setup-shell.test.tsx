import { render, screen, waitFor } from "@testing-library/react";

import { beforeEach, describe, expect, it, vi } from "vitest";

import SetupLayout from "@/app/(setup)/layout";
import SetupShell from "@/components/SetupShell";
import { PRIMARY_NAV_LINKS } from "@/lib/navigation";

const navigationMocks = vi.hoisted(() => ({ replace: vi.fn(), pathname: "/onboarding" }));

vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: navigationMocks.replace }),
  usePathname: () => navigationMocks.pathname,
}));

vi.mock("next/link", () => ({
  default: ({ href, children, ...props }: { href: string; children: React.ReactNode }) => (
    <a href={href} {...props}>
      {children}
    </a>
  ),
}));

type StateStatus = "in_progress" | "completed";

function stubBackend(stateStatus: StateStatus, stateOk = true) {
  vi.stubGlobal(
    "fetch",
    vi.fn((url: unknown) => {
      const u = String(url);
      if (u.includes("/api/auth/me")) {
        return Promise.resolve({
          ok: true,
          status: 200,
          json: () => Promise.resolve({ name: "Ada Lovelace", email: "ada@example.com" }),
        });
      }
      if (u.includes("/api/onboarding/state")) {
        return Promise.resolve({
          ok: stateOk,
          status: stateOk ? 200 : 500,
          json: () =>
            Promise.resolve(
              stateOk
                ? {
                    version: 2,
                    step: "resume",
                    status: stateStatus,
                    completed_at: null,
                    created_at: "2026-01-01T00:00:00+00:00",
                    updated_at: "2026-01-01T00:00:00+00:00",
                  }
                : { detail: "state unavailable" }
            ),
        });
      }
      if (u.includes("/api/health")) {
        return Promise.resolve({ ok: true, json: () => Promise.resolve({ status: "ok", mock: true }) });
      }
      return Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve({ detail: "not found" }) });
    })
  );
}

describe("SetupShell (Task 14 focused setup shell)", () => {
  beforeEach(() => {
    navigationMocks.replace.mockClear();
  });

  it("shows branding, Profile setup heading, server-owned step progress, privacy reassurance, and account access — without workspace navigation", async () => {
    stubBackend("in_progress");
    render(
      <SetupShell>
        <div>setup form content</div>
      </SetupShell>
    );

    expect(screen.getByRole("link", { name: "RDS Career Atlas" })).toHaveAttribute("href", "/");
    expect(screen.getByRole("heading", { name: "Profile setup" })).toBeInTheDocument();
    expect(await screen.findByText("Step 1 of 6 · Resume")).toBeInTheDocument();
    expect(screen.getByText(/never sent to a model unless you explicitly run a tool/i)).toBeInTheDocument();
    expect(screen.getByText("setup form content")).toBeInTheDocument();
    // Sign-out/account access stays available during setup.
    expect(await screen.findByRole("button", { name: "Account menu for Ada Lovelace" })).toBeInTheDocument();
    // The full workspace navigation is hidden during setup.
    for (const link of PRIMARY_NAV_LINKS) {
      expect(screen.queryByRole("link", { name: link.label })).not.toBeInTheDocument();
    }
  });

  it("shows an honest alert when the setup state cannot be loaded", async () => {
    stubBackend("in_progress", false);
    render(<SetupShell>{<div>setup form content</div>}</SetupShell>);
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(screen.getByText("setup form content")).toBeInTheDocument();
  });

  it("setup layout lets an incomplete authenticated user stay on /onboarding without a redirect loop", async () => {
    stubBackend("in_progress");
    render(
      <SetupLayout>
        <div>onboarding page body</div>
      </SetupLayout>
    );
    expect(await screen.findByText("onboarding page body")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Profile setup" })).toBeInTheDocument();
    await waitFor(() => expect(navigationMocks.replace).not.toHaveBeenCalled());
  });
});
