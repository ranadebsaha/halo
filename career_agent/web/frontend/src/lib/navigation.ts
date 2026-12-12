import {
  Activity,
  Briefcase,
  CalendarDays,
  CircleUserRound,
  LayoutDashboard,
  type LucideIcon,
} from "lucide-react";

// Every workspace route that is still an entry point, in the order the public
// landing footer lists it. Two preserved routes are deliberately not entry
// points any more; see RETIRED_ENTRY_POINTS.
export const NAV_LINKS = [
  { href: "/dashboard", label: "Workspace" },
  { href: "/targets", label: "Target Workspace" },
  { href: "/resume", label: "Adaptive Diagnostic" },
  { href: "/roadmap", label: "Roadmap" },
  { href: "/actions", label: "Recommended Actions" },
  { href: "/jobs", label: "Job Match" },
  { href: "/calendar", label: "Calendar" },
  { href: "/activity", label: "Activity Tracker" },
  { href: "/mail", label: "Email Triage" },
  { href: "/posts", label: "Social Drafts" },
] as const;

// Task 14: the permanent primary navigation is deliberately five entries.
export const PRIMARY_NAV_LINKS: readonly { href: string; label: string; icon: LucideIcon }[] = [
  { href: "/dashboard", label: "Workspace", icon: LayoutDashboard },
  { href: "/jobs", label: "Jobs", icon: Briefcase },
  { href: "/calendar", label: "Calendar", icon: CalendarDays },
  { href: "/activity", label: "Activity", icon: Activity },
  { href: "/profile", label: "Profile", icon: CircleUserRound },
] as const;

// Preserved routes exposed under the labelled secondary "More tools" area —
// not equal primary navigation entries.
export const SECONDARY_NAV_LINKS = NAV_LINKS.filter(
  (link) => !PRIMARY_NAV_LINKS.some((primary) => primary.href === link.href)
);

// Task 24: routes that exist but are no longer offered as entry points,
// because the rebuild replaced the flow they opened. Both stay reachable by
// URL so bookmarks and saved `next=` targets keep working, and both keep their
// regression tests.
export const RETIRED_ENTRY_POINTS: readonly { href: string; label: string; replacement: string }[] = [
  {
    href: "/onboarding",
    label: "Onboarding",
    // Task 14 made setup server-owned: the route redirects incomplete accounts
    // there from the workspace guard, and the dashboard, profile, and diagnostic
    // pages each link to it in context. A permanent navigation entry to a flow
    // the account state already decides was a second, redundant way in.
    replacement: "server-owned onboarding state plus in-context setup links",
  },
  {
    href: "/guidance",
    label: "Career Guidance",
    // Task 21 put the assistant in a rail on every workspace page, with
    // server-assembled trusted context and a "Context used" disclosure. The
    // retired page asked the user to paste the context themselves.
    replacement: "the contextual assistant rail",
  },
] as const;
