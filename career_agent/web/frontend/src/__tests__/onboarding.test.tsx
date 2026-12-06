import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import OnboardingPage from "@/app/(workspace)/onboarding/page";
import WorkspaceLayout from "@/app/(workspace)/layout";

const fetchMock = vi.fn((url: unknown, init?: RequestInit) => {
  const u = String(url);
  const body = init?.body ? JSON.parse(String(init.body)) : {};
  if (u.includes("/api/auth/me")) {
    return Promise.resolve({ ok: fetchMock.__meOk, status: fetchMock.__meOk ? 200 : 401, json: () => Promise.resolve({ detail: "no session" }) });
  }
  if (u.includes("/api/health")) {
    return Promise.resolve({ ok: true, json: () => Promise.resolve({ status: "ok", mock: true }) });
  }
  if (u.includes("/api/records/resume-metadata")) {
    return Promise.resolve({ ok: true, json: () => Promise.resolve({ id: 1, ...body }) });
  }
  if (u.includes("/api/records/profile")) {
    return Promise.resolve({ ok: true, json: () => Promise.resolve({ user_id: 1, ...body }) });
  }
  if (u.includes("/api/records/onboarding")) {
    return Promise.resolve({ ok: true, json: () => Promise.resolve({ user_id: 1, answers: body.answers }) });
  }
  return Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve({ detail: "not found" }) });
}) as ReturnType<typeof vi.fn> & { __meOk: boolean };

const navigationMocks = vi.hoisted(() => ({ replace: vi.fn(), pathname: "/onboarding" }));

vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: navigationMocks.replace }),
  usePathname: () => navigationMocks.pathname,
  useSearchParams: () => new URLSearchParams(),
}));

vi.mock("next/link", () => ({
  default: ({ href, children, ...props }: { href: string; children: React.ReactNode }) => (
    <a href={href} {...props}>
      {children}
    </a>
  ),
}));

function fileOf(name: string, type: string, size?: number): File {
  const file = new File(["dummy-bytes"], name, { type });
  if (size !== undefined) Object.defineProperty(file, "size", { value: size });
  return file;
}

function callsTo(pathPart: string) {
  return fetchMock.mock.calls.filter(([url]) => String(url).includes(pathPart));
}

describe("OnboardingPage", () => {
  beforeEach(() => {
    fetchMock.mockClear();
    fetchMock.__meOk = true;
    vi.stubGlobal("fetch", fetchMock);
  });

  it("rejects an unsupported file type with a field-associated error and sends nothing", () => {
    render(<OnboardingPage />);
    fireEvent.change(screen.getByLabelText("Resume file"), { target: { files: [fileOf("cv.txt", "text/plain")] } });
    expect(screen.getByRole("alert")).toHaveTextContent("Unsupported file type");
    expect(callsTo("/api/records/resume-metadata")).toHaveLength(0);
  });

  it("rejects an empty file", () => {
    render(<OnboardingPage />);
    fireEvent.change(screen.getByLabelText("Resume file"), { target: { files: [fileOf("empty.pdf", "application/pdf", 0)] } });
    expect(screen.getByRole("alert")).toHaveTextContent("empty");
    expect(callsTo("/api/records/resume-metadata")).toHaveLength(0);
  });

  it("rejects a file over 50 MB", () => {
    render(<OnboardingPage />);
    fireEvent.change(screen.getByLabelText("Resume file"), {
      target: { files: [fileOf("big.pdf", "application/pdf", 51 * 1024 * 1024)] },
    });
    expect(screen.getByRole("alert")).toHaveTextContent("50 MB");
    expect(callsTo("/api/records/resume-metadata")).toHaveLength(0);
  });

  it("saves metadata only (never file content), shows editable mock extraction, and saves profile + answers", async () => {
    render(<OnboardingPage />);
    fireEvent.change(screen.getByLabelText("Resume file"), {
      target: { files: [fileOf("ada-cv.pdf", "application/pdf", 2048)] },
    });

    expect(await screen.findByText("Saved locally — metadata only")).toBeInTheDocument();
    expect(screen.getByText("Local mock extraction — not real parsing")).toBeInTheDocument();

    const metaCalls = callsTo("/api/records/resume-metadata");
    expect(metaCalls).toHaveLength(1);
    expect(metaCalls[0][1]).toMatchObject({ credentials: "include" });
    const metaBody = JSON.parse(String(metaCalls[0][1]?.body));
    expect(Object.keys(metaBody).sort()).toEqual(["extraction_status", "file_name", "file_type", "size_bytes"]);
    expect(metaBody).toEqual({
      file_name: "ada-cv.pdf",
      file_type: "application/pdf",
      size_bytes: 2048,
      extraction_status: "mock-extracted",
    });
    expect(String(metaCalls[0][1]?.body)).not.toContain("dummy-bytes");

    // Every extracted field is editable before saving.
    const headline = screen.getByLabelText("Headline");
    expect((headline as HTMLInputElement).value).toContain("Mock-extracted");
    fireEvent.change(headline, { target: { value: "CS graduate targeting SWE roles" } });
    fireEvent.click(screen.getByRole("button", { name: "Save profile" }));
    await screen.findByText("Profile saved");
    const profileBody = JSON.parse(String(callsTo("/api/records/profile")[0][1]?.body));
    expect(profileBody.headline).toBe("CS graduate targeting SWE roles");

    fireEvent.change(screen.getByLabelText("Target role"), { target: { value: "Graduate SWE" } });
    fireEvent.change(screen.getByLabelText("Preferred work mode"), { target: { value: "Hybrid" } });
    fireEvent.change(screen.getByLabelText("Preparation focus"), { target: { value: "DSA" } });
    fireEvent.click(screen.getByRole("button", { name: "Save answers" }));
    await screen.findByText("Answers saved");
    const answersBody = JSON.parse(String(callsTo("/api/records/onboarding")[0][1]?.body));
    expect(answersBody.answers).toEqual({ target_role: "Graduate SWE", work_mode: "Hybrid", preparation_focus: "DSA" });
  });
});

describe("signed-out onboarding protection", () => {
  beforeEach(() => {
    fetchMock.mockClear();
    navigationMocks.replace.mockClear();
    fetchMock.__meOk = false; // backend has no valid session cookie
    vi.stubGlobal("fetch", fetchMock);
  });

  it("redirects to /sign-in and renders no workspace content without a backend session", async () => {
    render(
      <WorkspaceLayout>
        <div>Resume Onboarding content</div>
      </WorkspaceLayout>
    );
    await waitFor(() => expect(navigationMocks.replace).toHaveBeenCalledWith("/sign-in?next=%2Fonboarding"));
    expect(screen.queryByText("Resume Onboarding content")).not.toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("Verifying session");
    // /api/auth/me was consulted with credentials before any redirect
    const meCall = callsTo("/api/auth/me")[0];
    expect(meCall?.[1]).toMatchObject({ credentials: "include" });
  });
});
