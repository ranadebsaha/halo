import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import LandingPage from "@/app/(public)/page";
import PublicShell from "@/components/PublicShell";
import { NAV_LINKS } from "@/lib/navigation";

vi.mock("next/link", () => ({
  default: ({ href, children, ...props }: { href: string; children: React.ReactNode }) => (
    <a href={href} {...props}>
      {children}
    </a>
  ),
}));

const EMOJI = /[\u{1F000}-\u{1FAFF}\u{2600}-\u{27BF}\u{2190}-\u{21FF}\u{2B00}-\u{2BFF}]/u;

function stubFetch(meStatus: number) {
  vi.stubGlobal(
    "fetch",
    vi.fn((url: unknown) => {
      const u = String(url);
      if (u.includes("/api/auth/me")) {
        return Promise.resolve({
          ok: meStatus === 200,
          status: meStatus,
          json: () => Promise.resolve(meStatus === 200 ? { name: "Ada", email: "ada@example.com" } : { detail: "no session" }),
        });
      }
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ status: "ok", mock: true }) });
    })
  );
}

describe("LandingPage", () => {
  beforeEach(() => stubFetch(401));

  it("states the value proposition and the three-step workflow", () => {
    render(<LandingPage />);
    expect(screen.getByRole("heading", { name: /grounded career workspace/i })).toBeInTheDocument();
    expect(screen.getByText("Resume and goals")).toBeInTheDocument();
    expect(screen.getByText("Diagnostics and roadmap")).toBeInTheDocument();
    expect(screen.getByText("Opportunities and activity tracking")).toBeInTheDocument();
  });

  it("states the grounded-safety and privacy notes", () => {
    render(<LandingPage />);
    expect(screen.getByText(/never invents a job, link, course, event, or outcome/i)).toBeInTheDocument();
    expect(screen.getByText(/makes no hiring/i)).toBeInTheDocument();
    expect(screen.getByText(/private, local-first prototype/i)).toBeInTheDocument();
  });

  it("signed out: hero CTA says exactly Get started and goes to /sign-in; no Google wording on the landing page", async () => {
    stubFetch(401);
    render(<LandingPage />);
    const cta = await screen.findByRole("link", { name: "Get started" });
    expect(cta).toHaveAttribute("href", "/sign-in");
    expect(screen.queryByText(/continue with google/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/sign in with google/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/sign-in is planned/i)).not.toBeInTheDocument();
  });

  it("signed in: hero CTA says Get started and goes to /dashboard", async () => {
    stubFetch(200);
    render(<LandingPage />);
    const cta = await screen.findByRole("link", { name: "Get started" });
    expect(cta).toHaveAttribute("href", "/dashboard");
  });

  it("contains no emoji", () => {
    const { container } = render(<LandingPage />);
    expect(container.textContent ?? "").not.toMatch(EMOJI);
  });
});

describe("PublicShell navigation states", () => {
  it("signed out: shows Log in and Register, both to /sign-in, and no Mock mode wording", async () => {
    stubFetch(401);
    render(
      <PublicShell>
        <div>landing content</div>
      </PublicShell>
    );
    expect(await screen.findByRole("link", { name: "Log in" })).toHaveAttribute("href", "/sign-in");
    expect(screen.getByRole("link", { name: "Register" })).toHaveAttribute("href", "/sign-in");
    expect(screen.queryByRole("link", { name: "Get started" })).not.toBeInTheDocument();
    expect(screen.queryByText(/continue with google/i)).not.toBeInTheDocument();
    expect(screen.queryByText("Mock mode")).not.toBeInTheDocument();
    expect(screen.getByText("landing content")).toBeInTheDocument();
    const footerNav = screen.getByRole("navigation", { name: "Workspace" });
    expect(footerNav.querySelectorAll("a")).toHaveLength(NAV_LINKS.length);
  });

  it("signed in: primary CTA is Dashboard to /dashboard", async () => {
    stubFetch(200);
    render(
      <PublicShell>
        <div>landing content</div>
      </PublicShell>
    );
    expect(await screen.findByRole("link", { name: "Dashboard" })).toHaveAttribute("href", "/dashboard");
    expect(screen.queryByRole("link", { name: "Log in" })).not.toBeInTheDocument();
  });
});
