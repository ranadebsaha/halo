import { describe, expect, it } from "vitest";

import { NAV_LINKS, PRIMARY_NAV_LINKS, RETIRED_ENTRY_POINTS, SECONDARY_NAV_LINKS } from "@/lib/navigation";

// Task 24 consolidation review. These are the navigation contract checks: the
// five primary destinations from the specification, one entry point per route,
// no duplicated or retired destination, and nothing offered that has no page.

const SPEC_PRIMARY_DESTINATIONS = [
  { href: "/dashboard", label: "Workspace" },
  { href: "/jobs", label: "Jobs" },
  { href: "/calendar", label: "Calendar" },
  { href: "/activity", label: "Activity" },
  { href: "/profile", label: "Profile" },
];

// Every page under `src/app/(workspace)`, the routes navigation may point at.
const WORKSPACE_PAGES = [
  "/actions",
  "/activity",
  "/calendar",
  "/dashboard",
  "/guidance",
  "/jobs",
  "/mail",
  "/posts",
  "/profile",
  "/resume",
  "/roadmap",
  "/targets",
];

// The focused setup flow, which is not a workspace destination.
const SETUP_ROUTES = ["/onboarding"];

describe("navigation contract (Task 24)", () => {
  it("keeps exactly the five primary destinations the specification names", () => {
    expect(PRIMARY_NAV_LINKS.map(({ href, label }) => ({ href, label }))).toEqual(SPEC_PRIMARY_DESTINATIONS);
  });

  it("offers each route once, across both navigation groups", () => {
    const hrefs = [...PRIMARY_NAV_LINKS, ...SECONDARY_NAV_LINKS].map((link) => link.href);
    expect(new Set(hrefs).size).toBe(hrefs.length);
  });

  it("does not offer a second destination under a name another destination already uses", () => {
    const labels = NAV_LINKS.map((link) => link.label.toLowerCase());
    expect(new Set(labels).size).toBe(labels.length);
  });

  it("only offers routes that have a page", () => {
    for (const href of [...PRIMARY_NAV_LINKS, ...SECONDARY_NAV_LINKS].map((link) => link.href)) {
      expect(WORKSPACE_PAGES).toContain(href);
    }
  });

  it("keeps the retired entry points reachable by URL but out of the navigation", () => {
    const offered = [...PRIMARY_NAV_LINKS, ...SECONDARY_NAV_LINKS].map((link) => link.href);
    expect(RETIRED_ENTRY_POINTS.map((entry) => entry.href).sort()).toEqual(["/guidance", "/onboarding"]);
    for (const retired of RETIRED_ENTRY_POINTS) {
      // Still a real page, so old links and saved `next=` targets keep working.
      expect([...WORKSPACE_PAGES, ...SETUP_ROUTES]).toContain(retired.href);
      expect(offered).not.toContain(retired.href);
      expect(retired.replacement).not.toBe("");
    }
  });

  it("accounts for every page: offered, retired, or the setup flow", () => {
    const accounted = new Set([
      ...[...PRIMARY_NAV_LINKS, ...SECONDARY_NAV_LINKS].map((link) => link.href),
      ...RETIRED_ENTRY_POINTS.map((entry) => entry.href),
      ...SETUP_ROUTES,
    ]);
    for (const page of WORKSPACE_PAGES) {
      expect(accounted).toContain(page);
    }
  });
});
