import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import SignInPage from "@/app/(public)/sign-in/page";

const mocks = vi.hoisted(() => ({ search: "next=/jobs" }));

vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams(mocks.search),
  useRouter: () => ({ replace: vi.fn() }),
}));

vi.mock("next/link", () => ({
  default: ({ href, children, ...props }: { href: string; children: React.ReactNode }) => (
    <a href={href} {...props}>
      {children}
    </a>
  ),
}));

function stubMe(status: number) {
  vi.stubGlobal(
    "fetch",
    vi.fn((url: unknown) => {
      if (String(url).includes("/api/auth/me")) {
        return Promise.resolve({
          ok: status === 200,
          status,
          json: () => Promise.resolve(status === 200 ? { name: "Ada", email: "ada@example.com" } : { detail: "no session" }),
        });
      }
      return Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve({}) });
    })
  );
}

describe("SignInPage", () => {
  beforeEach(() => {
    mocks.search = "next=/jobs";
  });

  it("signed out: shows a real Continue with Google action that starts the backend OAuth flow", async () => {
    stubMe(401);
    render(<SignInPage />);
    const cta = await screen.findByRole("link", { name: /continue with google/i });
    expect(cta).toHaveAttribute("href", expect.stringContaining("/api/auth/google/start"));
    expect(cta).toHaveAttribute("href", expect.stringContaining("next=%2Fjobs"));
    // no local fake sign-in form
    expect(screen.queryByLabelText("Display name")).not.toBeInTheDocument();
    expect(screen.queryByText(/mock sign-in/i)).not.toBeInTheDocument();
  });

  it("signed in: offers a dashboard link instead", async () => {
    stubMe(200);
    render(<SignInPage />);
    const cta = await screen.findByRole("link", { name: /go to dashboard/i });
    expect(cta).toHaveAttribute("href", "/jobs");
    expect(screen.queryByRole("link", { name: /continue with google/i })).not.toBeInTheDocument();
  });
});
