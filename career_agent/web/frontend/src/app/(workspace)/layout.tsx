"use client";

import type { ReactNode } from "react";

import AppShell from "@/components/AppShell";
import AssistantRail from "@/components/AssistantRail";
import RouteGuard from "@/components/RouteGuard";

export default function WorkspaceLayout({ children }: { children: ReactNode }) {
  return (
    <RouteGuard>
      <AppShell>{children}</AppShell>
      <AssistantRail />
    </RouteGuard>
  );
}
