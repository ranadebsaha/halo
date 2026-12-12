import { fireEvent, render, screen } from "@testing-library/react";

import { beforeEach, describe, expect, it, vi } from "vitest";

import AppShell from "@/components/AppShell";

import { NAV_LINKS, PRIMARY_NAV_LINKS, RETIRED_ENTRY_POINTS, SECONDARY_NAV_LINKS } from "@/lib/navigation";

vi.mock("next/navigation", () => ({
  usePathname: () => "/dashboard",
  useRouter: () => ({ replace: vi.fn(), push: vi.fn() }),
}));

vi.mock("next/link", () => ({
  default: ({ href, children, ...props }: { href: string; children: React.ReactNode }) => (
    <a href={href} {...props}>
      {children}
    </a>
  ),
}));

function renderShell() {
  return render(
    <AppShell>
      <div>page content</div>
    </AppShell>
  );
}

describe("AppShell (Task 14 reduced navigation)", () => {
  beforeEach(() => {
    vi.stubGlobal(
      "fetch",
      vi.fn((url: unknown) => {
        const u = String(url);
        if (u.includes("/api/auth/me")) {
          return Promise.resolve({ ok: false, status: 401, json: () => Promise.resolve({ detail: "no session" }) });
        }
        return Promise.resolve({ ok: true, json: () => Promise.resolve({ status: "ok", mock: true }) });
      })
    );
  });

  it("renders exactly the five primary navigation entries and page content", async () => {
    renderShell();
    expect(PRIMARY_NAV_LINKS).toHaveLength(5);
    for (const link of PRIMARY_NAV_LINKS) {
      expect(screen.getAllByRole("link", { name: link.label }).length).toBeGreaterThanOrEqual(1);
      expect(screen.getAllByRole("link", { name: link.label })[0]).toHaveAttribute("href", link.href);
    }
    // Preserved tool routes are not primary entries.
    for (const link of SECONDARY_NAV_LINKS) {
      expect(screen.queryByRole("link", { name: link.label })).not.toBeInTheDocument();
    }
    expect(screen.getByText("page content")).toBeInTheDocument();
    expect((await screen.findAllByText("Mock mode")).length).toBeGreaterThanOrEqual(1);
  });

  it("exposes every preserved route under the labelled secondary More tools disclosure", async () => {
    renderShell();
    expect(SECONDARY_NAV_LINKS.map((l) => l.href).sort()).toEqual(
      ["/targets", "/resume", "/roadmap", "/actions", "/mail", "/posts"].sort()
    );
    const toggle = screen.getAllByRole("button", { name: /More tools/ })[0];
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    const group = screen.getAllByRole("group", { name: "More tools" })[0];
    for (const link of SECONDARY_NAV_LINKS) {
      expect(group.querySelector(`a[href="${link.href}"]`)).not.toBeNull();
    }
    // Task 24: the retired entry points are not offered anywhere in the shell.
    for (const retired of RETIRED_ENTRY_POINTS) {
      expect(group.querySelector(`a[href="${retired.href}"]`)).toBeNull();
      expect(screen.queryByRole("link", { name: retired.label })).not.toBeInTheDocument();
    }
    // Platform-wide: primary + secondary is every live workspace route.
    expect(PRIMARY_NAV_LINKS.length + SECONDARY_NAV_LINKS.length).toBe(NAV_LINKS.length + 1); // +1: /profile
  });

  it("collapses navigation behind a toggle on small screens and lists primary + more tools", async () => {
    renderShell();
    expect((await screen.findAllByText("Mock mode")).length).toBeGreaterThanOrEqual(1);
    const toggle = screen.getByRole("button", { name: "Open navigation" });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByLabelText("Mobile")).not.toBeInTheDocument();

    fireEvent.click(toggle);
    expect(screen.getByRole("button", { name: "Close navigation" })).toHaveAttribute("aria-expanded", "true");
    const mobileNav = screen.getByLabelText("Mobile");
    for (const link of PRIMARY_NAV_LINKS) {
      expect(mobileNav.querySelector(`a[href="${link.href}"]`)).not.toBeNull();
    }
    fireEvent.click(screen.getAllByRole("button", { name: /More tools/ })[0]);
    for (const link of SECONDARY_NAV_LINKS) {
      expect(mobileNav.querySelector(`a[href="${link.href}"]`)).not.toBeNull();
    }

    fireEvent.click(screen.getByRole("button", { name: "Close navigation" }));
    expect(screen.queryByLabelText("Mobile")).not.toBeInTheDocument();
  });

  it("closes the mobile nav with Escape and returns focus to the toggle (Task 13 behavior intact)", async () => {
    renderShell();
    expect((await screen.findAllByText("Mock mode")).length).toBeGreaterThanOrEqual(1);
    const toggle = screen.getByRole("button", { name: "Open navigation" });
    fireEvent.click(toggle);
    expect(screen.getByLabelText("Mobile")).toBeInTheDocument();

    fireEvent.keyDown(window, { key: "Escape" });

    expect(screen.queryByLabelText("Mobile")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Open navigation" })).toHaveFocus();
  });

  it("closes the More tools disclosure with Escape, keeping it keyboard-operable (Task 24 review)", async () => {
    renderShell();
    expect((await screen.findAllByText("Mock mode")).length).toBeGreaterThanOrEqual(1);
    const toggle = screen.getAllByRole("button", { name: /More tools/ })[0];
    fireEvent.click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    expect(screen.getAllByRole("group", { name: "More tools" }).length).toBeGreaterThanOrEqual(1);

    fireEvent.keyDown(window, { key: "Escape" });

    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("group", { name: "More tools" })).not.toBeInTheDocument();
  });
});
