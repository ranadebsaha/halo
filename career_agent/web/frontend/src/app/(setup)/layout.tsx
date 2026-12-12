"use client";

import type { ReactNode } from "react";

import RouteGuard from "@/components/RouteGuard";
import SetupShell from "@/components/SetupShell";

// Task 14: the setup flow runs in the focused SetupShell — the full workspace
// navigation stays hidden while onboarding is incomplete. RouteGuard still
// verifies the backend session and lets completed users through on this route.
export default function SetupLayout({ children }: { children: ReactNode }) {
  return (
    <RouteGuard>
      <SetupShell>{children}</SetupShell>
    </RouteGuard>
  );
}
