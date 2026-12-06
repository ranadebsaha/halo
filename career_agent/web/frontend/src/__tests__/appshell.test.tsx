import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import AppShell from "@/components/AppShell";
import { NAV_LINKS } from "@/lib/navigation";

vi.mock("next/navigation", () => ({
  usePathname: () => "/guidance",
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

describe("AppShell", () => {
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

  it("renders navigation for all sections and page content", async () => {
    renderShell();
    for (const link of NAV_LINKS) {
      expect(screen.getByRole("link", { name: link.label })).toHaveAttribute("href", link.href);
    }
    expect(NAV_LINKS.length).toBeGreaterThanOrEqual(8);
    expect(screen.getByText("page content")).toBeInTheDocument();
    // flush the health-fetch state update inside act(); badge renders in rail and header
    expect((await screen.findAllByText("Mock mode")).length).toBeGreaterThanOrEqual(1);
  });

  it("collapses navigation behind a toggle on small screens", async () => {
    renderShell();
    // flush the health-fetch state update inside act()
    expect((await screen.findAllByText("Mock mode")).length).toBeGreaterThanOrEqual(1);
    const toggle = screen.getByRole("button", { name: "Open navigation" });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByLabelText("Mobile")).not.toBeInTheDocument();

    fireEvent.click(toggle);
    expect(screen.getByRole("button", { name: "Close navigation" })).toHaveAttribute("aria-expanded", "true");
    const mobileNav = screen.getByLabelText("Mobile");
    for (const link of NAV_LINKS) {
      expect(mobileNav.querySelector(`a[href="${link.href}"]`)).not.toBeNull();
    }

    fireEvent.click(screen.getByRole("button", { name: "Close navigation" }));
    expect(screen.queryByLabelText("Mobile")).not.toBeInTheDocument();
  });
});
