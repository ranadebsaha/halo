"use client";

import { useRouter, usePathname } from "next/navigation";

import { useEffect, useState } from "react";

import { getAuthMe, getOnboardingState } from "@/lib/api";
import { isSetupRoute, setupRouteForStep } from "@/lib/onboarding";

// Verifies the authoritative backend session (GET /api/auth/me, credentials
// included) before rendering any workspace content, then reads the server-owned
// onboarding state (Task 14): completed users enter the workspace, first-time
// or incomplete users are routed to the first incomplete setup route, and a
// refresh resumes the stored step. The localStorage mock copy is display-only
// and is never consulted here. Unauthenticated (401) sessions redirect to
// /sign-in with the requested route in `next`. While the status is loading (or
// a redirect is pending) only the accessible status screen renders — never the
// protected content.

type GateStatus = "loading" | "error" | "ready";

export default function RouteGuard({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [gate, setGate] = useState<GateStatus>("loading");
  const [allowed, setAllowed] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    setGate("loading");
    setAllowed(false);
    setError(null);
    (async () => {
      try {
        await getAuthMe();
      } catch {
        if (!cancelled) router.replace(`/sign-in?next=${encodeURIComponent(pathname)}`);
        return;
      }
      try {
        const state = await getOnboardingState();
        if (cancelled) return;
        // Onboarding requirements take priority over any requested destination:
        // only a completed version opens the workspace, and an incomplete user
        // already on a setup route stays there (no redirect loop).
        if (state.status === "completed" || isSetupRoute(pathname)) {
          setAllowed(true);
        } else {
          router.replace(setupRouteForStep(state.step));
        }
        setGate("ready");
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Could not load your setup status.");
          setGate("error");
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [pathname, router]);

  if (gate === "error") {
    return (
      <div
        role="alert"
        className="flex min-h-screen flex-col items-center justify-center gap-2 bg-paper px-4 text-center"
      >
        <p className="text-sm font-medium text-red-600">{error ?? "Something went wrong."}</p>
        <p className="text-sm text-slate-500">Your workspace was not opened. Reload the page to try again.</p>
      </div>
    );
  }

  if (!allowed) {
    return (
      <div
        role="status"
        aria-live="polite"
        className="flex min-h-screen items-center justify-center bg-paper text-sm text-slate-500"
      >
        Verifying session…
      </div>
    );
  }
  return <>{children}</>;
}
