import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import AccountMenu from "@/components/AccountMenu";

const mocks = vi.hoisted(() => ({ replace: vi.fn() }));

vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: mocks.replace }),
}));

function stubFetch() {
  vi.stubGlobal(
    "fetch",
    vi.fn((url: unknown) => {
      const u = String(url);
      if (u.includes("/api/auth/me")) {
        return Promise.resolve({
          ok: true,
          json: () => Promise.resolve({ name: "Ada Lovelace", email: "ada@example.com" }),
        });
      }
      if (u.includes("/api/auth/sign-out")) {
        return Promise.resolve({ ok: true, json: () => Promise.resolve({ signed_out: true }) });
      }
      return Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve({}) });
    })
  );
}

describe("AccountMenu", () => {
  beforeEach(() => {
    mocks.replace.mockClear();
    stubFetch();
  });

  it("loads the profile from the authoritative backend session and signs out via the backend", async () => {
    render(<AccountMenu />);
    const trigger = await screen.findByRole("button", { name: "Account menu for Ada Lovelace" });
    expect(trigger).toHaveAttribute("aria-expanded", "false");
    expect(screen.getByText("AL")).toBeInTheDocument();

    fireEvent.click(trigger);
    const menu = screen.getByRole("menu", { name: "Account" });
    expect(menu).toHaveTextContent("ada@example.com");
    // the full email must be readable, never cut off with an ellipsis
    const email = screen.getByText("ada@example.com");
    expect(email).toHaveClass("break-all");
    expect(email).not.toHaveClass("truncate");

    fireEvent.click(screen.getByRole("menuitem", { name: /sign out/i }));
    await waitFor(() => expect(mocks.replace).toHaveBeenCalledWith("/"));
    const calls = vi.mocked(fetch).mock.calls;
    const meCall = calls.find(([url]) => String(url).includes("/api/auth/me"));
    const outCall = calls.find(([url]) => String(url).includes("/api/auth/sign-out"));
    expect(meCall?.[1]).toMatchObject({ credentials: "include" });
    expect(outCall?.[1]).toMatchObject({ credentials: "include" });
  });

  it("closes the menu with Escape", async () => {
    render(<AccountMenu />);
    const trigger = await screen.findByRole("button", { name: /account menu/i });
    fireEvent.click(trigger);
    expect(screen.getByRole("menu")).toBeInTheDocument();
    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();
  });

  it("closes the menu on outside click", async () => {
    render(
      <div>
        <AccountMenu />
        <button type="button">outside</button>
      </div>
    );
    const trigger = await screen.findByRole("button", { name: /account menu/i });
    fireEvent.click(trigger);
    expect(screen.getByRole("menu")).toBeInTheDocument();
    fireEvent.mouseDown(screen.getByRole("button", { name: "outside" }));
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();
  });

  it("upward (desktop rail): trigger is a full-width 44px rail control and the menu is compact, upward, and contained within the rail", async () => {
    render(<AccountMenu onDark upward />);
    const trigger = await screen.findByRole("button", { name: /account menu/i });
    expect(trigger).toHaveClass("w-full");
    expect(trigger).toHaveClass("min-h-11");
    fireEvent.click(trigger);
    const menu = screen.getByRole("menu", { name: "Account" });
    // opens upward, inset on both sides so it can never spill outside the rail
    expect(menu).toHaveClass("bottom-full");
    expect(menu).toHaveClass("left-0");
    expect(menu).toHaveClass("right-0");
    expect(menu).not.toHaveClass("top-full");
    expect(menu).not.toHaveClass("w-64"); // no oversized detached dropdown
    expect(menu).toHaveTextContent("ada@example.com");
    expect(screen.getByRole("menuitem", { name: /sign out/i })).toBeInTheDocument();
    expect(trigger).toHaveAttribute("aria-expanded", "true");
  });

  it("downward (mobile header default): menu opens below the trigger", async () => {
    render(<AccountMenu />);
    const trigger = await screen.findByRole("button", { name: /account menu/i });
    fireEvent.click(trigger);
    const menu = screen.getByRole("menu", { name: "Account" });
    expect(menu).toHaveClass("top-full");
    expect(menu).not.toHaveClass("bottom-full");
  });
});
