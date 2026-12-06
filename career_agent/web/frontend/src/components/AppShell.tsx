"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { Menu, X } from "lucide-react";

import AccountMenu from "@/components/AccountMenu";
import MockBadge from "@/components/MockBadge";
import { NAV_LINKS } from "@/lib/navigation";

function NavLinks({ pathname, onNavigate, onDark = false }: { pathname: string; onNavigate?: () => void; onDark?: boolean }) {
  return (
    <>
      {NAV_LINKS.map((link) => {
        const active = pathname === link.href;
        return (
          <Link
            key={link.href}
            href={link.href}
            onClick={onNavigate}
            aria-current={active ? "page" : undefined}
            className={`flex min-h-11 items-center rounded-lg px-3 py-2.5 text-sm transition-colors duration-150 ${
              active
                ? onDark
                  ? "bg-white/10 font-semibold text-white"
                  : "bg-teal-50 font-semibold text-teal-900"
                : onDark
                  ? "text-slate-300 hover:bg-white/5 hover:text-white"
                  : "text-slate-600 hover:bg-slate-100 hover:text-ink"
            }`}
          >
            {link.label}
          </Link>
        );
      })}
    </>
  );
}

export default function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <div className="min-h-screen bg-paper text-ink md:flex">
      <aside className="hidden w-60 flex-col bg-ink p-4 text-white md:fixed md:inset-y-0 md:flex">
        <nav aria-label="Primary" className="flex flex-col gap-1">
          <NavLinks pathname={pathname} onDark />
        </nav>
        <div className="mt-auto flex flex-col gap-2 pt-4">
          <MockBadge onDark />
          <AccountMenu onDark upward />
        </div>
      </aside>
      <div className="flex min-h-screen flex-1 flex-col md:pl-60">
        <header className="sticky top-0 z-10 flex min-h-11 items-center gap-3 border-b border-slate-200 bg-paper/95 px-4 py-3 backdrop-blur">
          <button
            type="button"
            className="flex min-h-11 min-w-11 items-center justify-center rounded-lg text-ink transition-colors duration-150 hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600 md:hidden"
            aria-label={mobileOpen ? "Close navigation" : "Open navigation"}
            aria-expanded={mobileOpen}
            aria-controls="mobile-nav"
            onClick={() => setMobileOpen((open) => !open)}
          >
            {mobileOpen ? <X size={20} aria-hidden /> : <Menu size={20} aria-hidden />}
          </button>
          <Link href="/" className="text-lg font-bold tracking-tight text-ink">
            RDS Career Atlas
          </Link>
          <div className="ml-auto flex items-center gap-2 md:hidden">
            <MockBadge />
            <AccountMenu />
          </div>
        </header>
        {mobileOpen && (
          <nav id="mobile-nav" aria-label="Mobile" className="border-b border-slate-200 bg-paper px-4 py-2 md:hidden">
            <div className="flex flex-col gap-1">
              <NavLinks pathname={pathname} onNavigate={() => setMobileOpen(false)} />
            </div>
          </nav>
        )}
        <div className="flex-1">{children}</div>
      </div>
    </div>
  );
}
