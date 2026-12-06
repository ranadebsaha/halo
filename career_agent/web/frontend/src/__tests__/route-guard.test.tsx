import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import RouteGuard from "@/components/RouteGuard";

const mocks = vi.hoisted(() => ({
  replace: vi.fn(),
  pathname: "/guidance",
}));

vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: mocks.replace }),
  usePathname: () => mocks.pathname,
}));

function stubMe(status: number) {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue({
      ok: status === 200,
      status,
      json: () =>
        Promise.resolve(status === 200 ? { name: "Ada Lovelace", email: "ada@example.com" } : { detail: "no session" }),
    })
  );
}

describe("RouteGuard (backend-verified)", () => {
  beforeEach(() => {
    window.localStorage.clear();
    mocks.replace.mockClear();
  });

  it("shows an accessible loading state, verifies /api/auth/me with credentials, then renders children", async () => {
    stubMe(200);
    render(
      <RouteGuard>
        <div>secret workspace</div>
      </RouteGuard>
    );
    expect(screen.getByRole("status")).toHaveTextContent("Verifying session");
    expect(screen.queryByText("secret workspace")).not.toBeInTheDocument();

    expect(await screen.findByText("secret workspace")).toBeInTheDocument();
    expect(mocks.replace).not.toHaveBeenCalled();

    const call = vi.mocked(fetch).mock.calls.find(([url]) => String(url).includes("/api/auth/me"));
    expect(call).toBeDefined();
    expect(call?.[1]).toMatchObject({ credentials: "include" });
  });

  it("redirects to /sign-in with next on 401 and never renders workspace content", async () => {
    stubMe(401);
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
    stubMe(401); // backend says: no valid session cookie
    window.localStorage.setItem("anything", "forged"); // local state must be irrelevant
    render(
      <RouteGuard>
        <div>secret workspace</div>
      </RouteGuard>
    );
    await vi.waitFor(() => expect(mocks.replace).toHaveBeenCalledWith("/sign-in?next=%2Fguidance"));
    expect(screen.queryByText("secret workspace")).not.toBeInTheDocument();
  });
});
