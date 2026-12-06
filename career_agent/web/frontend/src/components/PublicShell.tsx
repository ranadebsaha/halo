"use client";

import Link from "next/link";
import type { ReactNode } from "react";

import { NAV_LINKS } from "@/lib/navigation";
import { useAuthStatus } from "@/lib/useAuthStatus";

const PRIMARY_CTA =
  "inline-flex min-h-11 items-center justify-center rounded-lg bg-teal-600 px-4 py-2.5 text-sm font-semibold text-white transition-colors duration-150 hover:bg-teal-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600 focus-visible:ring-offset-2 focus-visible:ring-offset-paper";
const SECONDARY_CTA =
  "inline-flex min-h-11 items-center justify-center rounded-lg border border-slate-300 bg-card px-4 py-2.5 text-sm font-semibold text-ink transition-colors duration-150 hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600 focus-visible:ring-offset-2 focus-visible:ring-offset-paper";

export default function PublicShell({ children }: { children: ReactNode }) {
  const { status } = useAuthStatus();

  return (
    <div className="flex min-h-screen flex-col bg-paper text-ink">
      <header className="sticky top-0 z-10 border-b border-slate-200 bg-paper/95 backdrop-blur">
        <div className="mx-auto flex min-h-11 w-full max-w-6xl items-center gap-3 px-4 py-3 sm:px-6">
          <Link href="/" className="text-lg font-bold tracking-tight text-ink">
            RDS Career Atlas
          </Link>
          <div className="ml-auto flex items-center gap-2">
            {status === "signed-in" ? (
              <Link href="/dashboard" className={PRIMARY_CTA}>
                Dashboard
              </Link>
            ) : (
              status === "signed-out" && (
                <>
                  <Link href="/sign-in" className={SECONDARY_CTA}>
                    Log in
                  </Link>
                  <Link href="/sign-in" className={PRIMARY_CTA}>
                    Register
                  </Link>
                </>
              )
            )}
          </div>
        </div>
      </header>
      <main className="flex-1">{children}</main>
      <footer className="border-t border-slate-200">
        <div className="mx-auto flex w-full max-w-6xl flex-wrap items-center gap-x-6 gap-y-2 px-4 py-6 sm:px-6">
          <span className="text-xs text-slate-500">Workspace:</span>
          <nav aria-label="Workspace" className="flex flex-wrap gap-x-4 gap-y-1">
            {NAV_LINKS.map((link) => (
              <Link key={link.href} href={link.href} className="text-sm text-slate-600 hover:text-teal-700">
                {link.label}
              </Link>
            ))}
          </nav>
        </div>
      </footer>
    </div>
  );
}
