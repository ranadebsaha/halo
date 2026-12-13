"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { ChevronDown, LogOut } from "lucide-react";

import { getAuthMe, signOut } from "@/lib/api";

function initialsOf(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return "?";
  return parts.slice(0, 2).map((part) => part[0]?.toUpperCase() ?? "").join("") || "?";
}

// Account menu for the authenticated backend session. `upward` is used by the
// desktop left rail (which sits at the bottom of the viewport) so the menu opens
// upward and stays fully visible; the mobile header menu opens downward.
export default function AccountMenu({ onDark = false, upward = false }: { onDark?: boolean; upward?: boolean }) {
  const router = useRouter();
  const [profile, setProfile] = useState<{ name: string; email: string } | null>(null);
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    let cancelled = false;
    getAuthMe()
      .then((me) => {
        if (!cancelled) setProfile(me);
      })
      .catch(() => {
        if (!cancelled) setProfile(null);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  function closeMenu({ returnFocus = false }: { returnFocus?: boolean } = {}) {
    setOpen(false);
    if (returnFocus) triggerRef.current?.focus();
  }

  useEffect(() => {
    if (!open) return;
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        event.stopPropagation();
        closeMenu({ returnFocus: true });
      }
    }
    function onPointerDown(event: MouseEvent) {
      if (rootRef.current && !rootRef.current.contains(event.target as Node)) {
        closeMenu();
      }
    }
    window.addEventListener("keydown", onKeyDown);
    document.addEventListener("mousedown", onPointerDown);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      document.removeEventListener("mousedown", onPointerDown);
    };
  }, [open]);

  if (!profile) return null;

  async function onSignOut() {
    closeMenu();
    try {
      await signOut(); // invalidates the server session and clears the HttpOnly cookie
    } finally {
      router.replace("/");
    }
  }

  const buttonTone = onDark
    ? "text-slate-200 hover:bg-white/10 focus-visible:ring-teal-400"
    : "text-ink hover:bg-slate-100 focus-visible:ring-teal-600";

  return (
    <div className={upward ? "relative min-w-0 w-full" : "relative min-w-0"} ref={rootRef}>
      <button
        ref={triggerRef}
        type="button"
        aria-haspopup="menu"
        aria-expanded={open}
        aria-label={`Account menu for ${profile.name}`}
        onClick={() => setOpen((value) => !value)}
        className={`flex min-h-11 w-full items-center gap-2 rounded-lg px-2 py-1.5 text-sm transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 ${buttonTone}`}
      >
        <span
          aria-hidden
          className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-teal-700 font-mono text-xs font-semibold text-white"
        >
          {initialsOf(profile.name)}
        </span>
        <span className="min-w-0 flex-1 truncate text-left font-medium">{profile.name}</span>
        <ChevronDown
          size={16}
          aria-hidden
          className={`shrink-0 ${open ? "rotate-180 transition-transform duration-150" : "transition-transform duration-150"}`}
        />
      </button>
      {open && (
        <div
          role="menu"
          aria-label="Account"
          className={`absolute z-30 max-w-[calc(100vw-2rem)] rounded-xl border border-slate-200 bg-card p-1.5 shadow-card ${
            upward
              ? "bottom-full left-0 right-0 mb-2" // compact, inset, fully contained within the rail
              : "top-full right-0 mt-2 w-72"
          }`}
        >
          <div className="px-2.5 py-1.5">
            <p className="break-words text-sm font-semibold text-ink">{profile.name}</p>
            <p className="break-all text-xs leading-relaxed text-slate-500">{profile.email}</p>
          </div>
          <button
            type="button"
            role="menuitem"
            onClick={onSignOut}
            className="flex min-h-11 w-full items-center gap-2 rounded-lg px-2.5 text-sm font-medium text-red-700 transition-colors duration-150 hover:bg-red-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-600"
          >
            <LogOut size={16} aria-hidden />
            Sign out
          </button>
        </div>
      )}
    </div>
  );
}
