"use client";

import Link from "next/link";

import { usePathname } from "next/navigation";

import { useEffect, useRef, useState } from "react";

import { BookOpenCheck, ChevronDown, ClipboardList, FolderOpen, Mail, Map, Menu, Share2, Target, X } from "lucide-react";

import AccountMenu from "@/components/AccountMenu";

import MockBadge from "@/components/MockBadge";

import { PRIMARY_NAV_LINKS, SECONDARY_NAV_LINKS } from "@/lib/navigation";

// Task 24: one icon per route that is still an entry point. `/onboarding` and
// `/guidance` are retired entry points (see `lib/navigation.ts`), so they carry
// no icon here and are never rendered in the disclosure.
const SECONDARY_ICONS: Record<string, React.ComponentType<{ size?: number; className?: string; "aria-hidden"?: boolean }>> = {
  "/targets": Target,
  "/resume": ClipboardList,
  "/roadmap": Map,
  "/actions": BookOpenCheck,
  "/mail": Mail,
  "/posts": Share2,
};

function linkClass(active: boolean, onDark: boolean): string {
  return `flex min-h-11 items-center gap-2.5 rounded-lg px-3 py-2.5 text-sm transition-colors duration-150 ${
    active
      ? onDark
        ? "bg-white/10 font-semibold text-white"
        : "bg-teal-50 font-semibold text-teal-900"
      : onDark
        ? "text-slate-300 hover:bg-white/5 hover:text-white"
        : "text-slate-600 hover:bg-slate-100 hover:text-ink"
  }`;
}

function PrimaryLinks({ pathname, onNavigate, onDark = false }: { pathname: string; onNavigate?: () => void; onDark?: boolean }) {
  return (
    <>
      {PRIMARY_NAV_LINKS.map((link) => {
        const active = pathname === link.href;
        return (
          <Link
            key={link.href}
            href={link.href}
            onClick={onNavigate}
            aria-current={active ? "page" : undefined}
            className={linkClass(active, onDark)}
          >
            <link.icon size={17} aria-hidden className="shrink-0" />
            {link.label}
          </Link>
        );
      })}
    </>
  );
}

// Task 14: the preserved tool routes live behind one clearly labelled
// secondary "More tools" disclosure instead of equal primary entries.
function MoreTools({
  pathname,
  open,
  onToggle,
  onNavigate,
  onDark = false,
}: {
  pathname: string;
  open: boolean;
  onToggle: () => void;
  onNavigate?: () => void;
  onDark?: boolean;
}) {
  return (
    <div>
      <button
        type="button"
        aria-expanded={open}
        aria-controls="more-tools-menu"
        onClick={onToggle}
        className={`flex min-h-11 w-full items-center gap-2.5 rounded-lg px-3 py-2.5 text-sm transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 ${
          onDark
            ? "text-slate-300 hover:bg-white/5 hover:text-white focus-visible:ring-teal-400"
            : "text-slate-600 hover:bg-slate-100 hover:text-ink focus-visible:ring-teal-600"
        }`}
      >
        <FolderOpen size={17} aria-hidden className="shrink-0" />
        More tools
        <ChevronDown
          size={15}
          aria-hidden
          className={`ml-auto shrink-0 transition-transform duration-150 ${open ? "rotate-180" : ""}`}
        />
      </button>
      {open && (
        <div id="more-tools-menu" role="group" aria-label="More tools" className="mt-1 flex flex-col gap-1">
          {SECONDARY_NAV_LINKS.map((link) => {
            const active = pathname === link.href;
            const Icon = SECONDARY_ICONS[link.href];
            return (
              <Link
                key={link.href}
                href={link.href}
                onClick={onNavigate}
                aria-current={active ? "page" : undefined}
                className={`${linkClass(active, onDark)} pl-9 text-[13px]`}
              >
                {Icon ? <Icon size={15} aria-hidden className="shrink-0" /> : null}
                {link.label}
              </Link>
            );
          })}
        </div>
      )}
    </div>
  );
}

export default function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [moreOpen, setMoreOpen] = useState(false);
  const toggleRef = useRef<HTMLButtonElement>(null);

  // Keyboard parity for the mobile nav and the "More tools" disclosure:
  // Escape closes the mobile nav and returns focus to its toggle, matching
  // the AccountMenu behaviour.
  useEffect(() => {
    if (!mobileOpen && !moreOpen) return;
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        if (mobileOpen) {
          setMobileOpen(false);
          toggleRef.current?.focus();
        }
        setMoreOpen(false);
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [mobileOpen, moreOpen]);

  return (
    <div className="min-h-screen bg-paper text-ink md:flex">
      <aside className="hidden w-60 flex-col bg-ink p-4 text-white md:fixed md:inset-y-0 md:flex">
        <nav aria-label="Primary" className="flex flex-col gap-1">
          <PrimaryLinks pathname={pathname} onDark />
          <MoreTools pathname={pathname} open={moreOpen} onToggle={() => setMoreOpen((v) => !v)} onDark />
        </nav>
        <div className="mt-auto flex flex-col gap-2 pt-4">
          <MockBadge onDark />
          <AccountMenu onDark upward />
        </div>
      </aside>
      <div className="flex min-h-screen flex-1 flex-col md:pl-60">
        <header className="sticky top-0 z-10 flex min-h-11 items-center gap-3 border-b border-slate-200 bg-paper/95 px-4 py-3 backdrop-blur">
          <button
            ref={toggleRef}
            type="button"
            className="flex min-h-11 min-w-11 items-center justify-center rounded-lg text-ink transition-colors duration-150 hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600 md:hidden"
            aria-label={mobileOpen ? "Close navigation" : "Open navigation"}
            aria-expanded={mobileOpen}
            aria-controls="mobile-nav"
            onClick={() => setMobileOpen((open) => !open)}
          >
            {mobileOpen ? <X size={20} aria-hidden /> : <Menu size={20} aria-hidden />}
          </button>
          <Link href="/" className="min-w-0 truncate text-lg font-bold tracking-tight text-ink">
            RDS Career Atlas
          </Link>
          <div className="ml-auto flex min-w-0 items-center gap-2 md:hidden">
            <MockBadge />
            <AccountMenu />
          </div>
        </header>
        {mobileOpen && (
          <nav id="mobile-nav" aria-label="Mobile" className="border-b border-slate-200 bg-paper px-4 py-2 md:hidden">
            <div className="flex flex-col gap-1">
              <PrimaryLinks pathname={pathname} onNavigate={() => setMobileOpen(false)} />
              <MoreTools
                pathname={pathname}
                open={moreOpen}
                onToggle={() => setMoreOpen((v) => !v)}
                onNavigate={() => setMobileOpen(false)}
              />
            </div>
          </nav>
        )}
        <div className="flex-1">{children}</div>
      </div>
    </div>
  );
}
