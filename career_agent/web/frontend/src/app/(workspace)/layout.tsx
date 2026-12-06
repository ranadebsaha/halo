"use client";

import type { ReactNode } from "react";

import AppShell from "@/components/AppShell";
import RouteGuard from "@/components/RouteGuard";

export default function WorkspaceLayout({ children }: { children: ReactNode }) {
  return (
    <RouteGuard>
      <AppShell>{children}</AppShell>
    </RouteGuard>
  );
}
