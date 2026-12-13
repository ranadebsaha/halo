"use client";

import Link from "next/link";

import { useEffect, useState } from "react";

import { ShieldCheck } from "lucide-react";

import AccountMenu from "@/components/AccountMenu";

import MockBadge from "@/components/MockBadge";

import { getOnboardingState } from "@/lib/api";
import { setupProgress } from "@/lib/onboarding";
import type { OnboardingState } from "@/lib/types";

// Task 14: focused setup shell for the guided entry. During onboarding the full
// workspace navigation stays hidden; the shell shows only the RDS Career Atlas
// branding, the current step/progress from the server-owned state, a privacy
// reassurance, and account/sign-out access.
export default function SetupShell({ children }: { children: React.ReactNode }) {
  const [state, setState] = useState<OnboardingState | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    function load() {
      getOnboardingState()
        .then((value) => {
          if (!cancelled) {
            setState(value);
            setError(null);
          }
        })
        .catch((err) => {
          if (!cancelled) setError(err instanceof Error ? err.message : "Could not load your setup progress.");
        });
    }
    load();
    // The onboarding page advances the server step without a route change, so
    // it announces each transition; without this the header stays on Step 1.
    window.addEventListener("rds:onboarding-changed", load);
    return () => {
      cancelled = true;
      window.removeEventListener("rds:onboarding-changed", load);
    };
  }, []);

  return (
    <div className="flex min-h-screen flex-col bg-paper text-ink">
      <header className="flex min-h-11 flex-wrap items-center gap-3 border-b border-slate-200 bg-paper/95 px-4 py-3">
        <Link href="/" className="shrink-0 text-lg font-bold tracking-tight text-ink">
          RDS Career Atlas
        </Link>
        <div className="ml-auto flex min-w-0 flex-wrap items-center justify-end gap-2">
          <MockBadge />
          <AccountMenu />
        </div>
      </header>
      <main className="mx-auto flex w-full max-w-2xl flex-1 flex-col px-4 py-10 sm:px-6">
        <p role="status" aria-live="polite" className="text-xs font-semibold uppercase tracking-wide text-teal-700">
          {state ? setupProgress(state) : "Loading your setup progress…"}
        </p>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight text-ink">Profile setup</h1>
        <p className="mt-2 flex items-start gap-2 text-sm text-slate-500">
          <ShieldCheck size={17} aria-hidden className="mt-0.5 shrink-0 text-teal-700" />
          Your answers stay in your own private local database and are never sent to a model unless you
          explicitly run a tool. A resume you choose is processed on the server only to extract profile
          fields for your review — the raw file and raw text are never stored.
        </p>
        {error && (
          <p role="alert" className="mt-4 text-sm text-red-600">
            {error}
          </p>
        )}
        <div className="mt-6 flex-1">{children}</div>
      </main>
    </div>
  );
}
