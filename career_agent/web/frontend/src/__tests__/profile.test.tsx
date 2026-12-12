import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import { beforeEach, describe, expect, it, vi } from "vitest";

import ProfilePage from "@/app/(workspace)/profile/page";

const navigationMocks = vi.hoisted(() => ({ replace: vi.fn() }));

vi.mock("next/navigation", () => ({
  usePathname: () => "/profile",
  useRouter: () => ({ replace: navigationMocks.replace, push: vi.fn() }),
}));

vi.mock("next/link", () => ({
  default: ({ href, children, ...props }: { href: string; children: React.ReactNode }) => (
    <a href={href} {...props}>
      {children}
    </a>
  ),
}));

function reviewedProfile() {
  return {
    full_name: "Ada Lovelace",
    headline: null,
    location: "Bengaluru",
    goal: "Backend engineer at a product company",
    work_mode: "Hybrid",
    experience_level: "fresher",
    preparation_focus: null,
    target_roles: ["Backend Engineer"],
    target_companies: ["Acme Corp"],
    preferred_locations: [{ value: "Bengaluru", provenance: "manual", id: 1, created_at: "t" }],
    education: [
      {
        id: 1,
        institution: "Example University",
        degree: "B.Tech",
        branch: "CSE",
        start_year: "2022",
        end_year: "2026",
        grade: null,
        created_at: "t",
        provenance: "manual",
      },
    ],
    experience: [],
    skills: [{ value: "Python", provenance: "manual", id: 1, created_at: "t" }],
    projects: [],
    certifications: [],
    achievements: [],
    links: [{ id: 1, label: "GitHub", url: "https://github.com/adalovelace", created_at: "t", provenance: "manual" }],
    reviewed_at: "2026-01-02T00:00:00+00:00",
    resume: { id: 1, file_name: "ada-cv.pdf", file_type: "application/pdf", size_bytes: 2048, extraction_status: "extracted", created_at: "t" },
  };
}

const fetchMock = vi.fn((url: unknown, init?: RequestInit) => {
  const u = String(url);
  const method = init?.method ?? "GET";
  if (u.includes("/api/auth/me")) {
    return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve({ name: "Ada Lovelace", email: "ada@example.com" }) });
  }
  if (u.includes("/api/profile") && method === "GET") {
    return Promise.resolve({ ok: true, json: () => Promise.resolve(reviewedProfile()) });
  }
  if (u.includes("/api/profile/career") && method === "DELETE") {
    const body = init?.body ? JSON.parse(String(init.body)) : {};
    if (fetchMock.__deleteFails) {
      return Promise.resolve({ ok: false, status: 500, json: () => Promise.resolve({ detail: "Career profile deletion failed and was rolled back; nothing was deleted." }) });
    }
    return Promise.resolve(
      body.confirmation === "DELETE MY CAREER PROFILE"
        ? { ok: true, status: 200, json: () => Promise.resolve({ deleted: { extraction_drafts: 1 }, onboarding: { step: "resume", status: "in_progress" } }) }
        : { ok: false, status: 422, json: () => Promise.resolve({ detail: "confirmation mismatch" }) }
    );
  }
  if (u.includes("/api/records/me") && method === "DELETE") {
    return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve({ deleted: { users: 1 } }) });
  }
  return Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve({ detail: "not found" }) });
}) as ReturnType<typeof vi.fn> & { __deleteFails: boolean };

describe("Profile page (Task 15/16 reviewed profile + lifecycle actions)", () => {
  beforeEach(() => {
    fetchMock.mockClear();
    fetchMock.__deleteFails = false;
    navigationMocks.replace.mockClear();
    vi.stubGlobal("fetch", fetchMock);
  });

  it("shows the reviewed profile with honest provenance, resume state, and an Edit profile action", async () => {
    render(<ProfilePage />);
    expect(screen.getByRole("status")).toHaveTextContent("Loading your profile");
    expect(await screen.findByText("Backend engineer at a product company")).toBeInTheDocument();
    expect(screen.getByText("ada@example.com")).toBeInTheDocument();
    expect(screen.getByText("Example University (B.Tech)")).toBeInTheDocument();
    expect(screen.getByText("GitHub: https://github.com/adalovelace")).toBeInTheDocument();
    expect(screen.getByText("Reviewed by you")).toBeInTheDocument();
    expect(screen.getByText(/extracted; only structured fields and metadata are kept/)).toBeInTheDocument();
    expect(screen.queryByText(/resume-extracted/i)).not.toBeInTheDocument();
    // Edit profile reopens the setup editor without resetting onboarding.
    expect(screen.getByRole("link", { name: "Edit profile" })).toHaveAttribute("href", "/onboarding");
    expect(screen.getByRole("link", { name: /Reopen profile setup editor/ })).toHaveAttribute("href", "/onboarding");
    expect(screen.getByRole("link", { name: /Target workspace/ })).toHaveAttribute("href", "/targets");
  });

  it("shows an honest alert on load failure", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn((url: unknown) => {
        if (String(url).includes("/api/auth/me")) {
          return Promise.resolve({ ok: false, status: 500, json: () => Promise.resolve({ detail: "boom" }) });
        }
        return Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve({ detail: "not found" }) });
      })
    );
    render(<ProfilePage />);
    expect(await screen.findByRole("alert")).toBeInTheDocument();
  });

  it("Delete career profile: disclosure list, typed confirmation gates the destructive button, success resets to setup", async () => {
    render(<ProfilePage />);
    await screen.findByText("Backend engineer at a product company");
    expect(screen.getByText("Delete career profile")).toBeInTheDocument();
    // Disclosure names exactly what is removed.
    expect(screen.getByText(/Resume metadata and all resume extraction runs\/drafts/)).toBeInTheDocument();
    expect(screen.getByText(/Diagnostic attempts and roadmap/)).toBeInTheDocument();
    expect(screen.getByText(/Applications, opportunities, events/)).toBeInTheDocument();
    // Kept items are stated too.
    expect(screen.getByText(/Kept: your Google-linked account/)).toBeInTheDocument();

    const destructive = screen.getByRole("button", { name: "Delete my career profile" });
    expect(destructive).toBeDisabled();
    fireEvent.change(screen.getByLabelText("Career profile deletion confirmation"), { target: { value: "delete my career profile" } });
    expect(destructive).toBeDisabled();
    fireEvent.change(screen.getByLabelText("Career profile deletion confirmation"), { target: { value: "DELETE MY CAREER PROFILE" } });
    expect(destructive).toBeEnabled();
    fireEvent.click(destructive);
    await waitFor(() => expect(navigationMocks.replace).toHaveBeenCalledWith("/onboarding"));
    const deleteCalls = fetchMock.mock.calls.filter(([u, i]) => String(u).includes("/api/profile/career") && (i as RequestInit)?.method === "DELETE");
    expect(deleteCalls).toHaveLength(1);
    expect(JSON.parse(String(deleteCalls[0][1]?.body))).toEqual({ confirmation: "DELETE MY CAREER PROFILE" });
  });

  it("Delete career profile failure shows a clear error and does not redirect", async () => {
    fetchMock.__deleteFails = true;
    render(<ProfilePage />);
    await screen.findByText("Backend engineer at a product company");
    fireEvent.change(screen.getByLabelText("Career profile deletion confirmation"), { target: { value: "DELETE MY CAREER PROFILE" } });
    fireEvent.click(screen.getByRole("button", { name: "Delete my career profile" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("rolled back; nothing was deleted");
    expect(navigationMocks.replace).not.toHaveBeenCalledWith("/onboarding");
  });

  it("Delete account remains a separate, clearly-labelled full-erasure action", async () => {
    render(<ProfilePage />);
    await screen.findByText("Backend engineer at a product company");
    const accountCard = screen.getByRole("heading", { name: "Delete account" }).closest("section,div");
    expect(accountCard?.textContent).toContain("full-erasure");
    expect(accountCard?.textContent).toContain("not just the career profile");
    const careerCard = screen.getByRole("heading", { name: "Delete career profile" }).closest("section,div");
    expect(careerCard?.textContent).not.toContain("full-erasure");
    // Two-step confirm, then DELETE /api/records/me and redirect home.
    fireEvent.click(screen.getByRole("button", { name: "Delete account" }));
    fireEvent.click(screen.getByRole("button", { name: /Click again to permanently delete the account/ }));
    await waitFor(() => expect(navigationMocks.replace).toHaveBeenCalledWith("/"));
    expect(fetchMock.mock.calls.some(([u, i]) => String(u).includes("/api/records/me") && (i as RequestInit)?.method === "DELETE")).toBe(true);
  });
});
