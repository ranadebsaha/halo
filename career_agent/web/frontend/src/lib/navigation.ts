import {
  Activity,
  Briefcase,
  CalendarDays,
  CircleUserRound,
  LayoutDashboard,
  type LucideIcon,
} from "lucide-react";

// Every existing workspace route, preserved during the migration. The public
// landing footer and the dashboard section grid still list all of them.
export const NAV_LINKS = [
  { href: "/dashboard", label: "Dashboard" },
  { href: "/targets", label: "Target Workspace" },
  { href: "/onboarding", label: "Onboarding" },
  { href: "/guidance", label: "Career Guidance" },
  { href: "/resume", label: "Resume Diagnostic" },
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
