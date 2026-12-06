"use client";

import { useRouter, usePathname } from "next/navigation";
import { useEffect, useState } from "react";

import { getAuthMe } from "@/lib/api";

// Verifies the authoritative backend session (GET /api/auth/me, credentials
// included) before rendering any workspace content. The localStorage mock copy
// is display-only and is never consulted here. Unauthenticated (401) or
// unverifiable sessions redirect to /sign-in with the requested route in `next`.
export default function RouteGuard({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [authed, setAuthed] = useState(false);

  useEffect(() => {
    let cancelled = false;
    getAuthMe()
      .then(() => {
        if (!cancelled) setAuthed(true);
      })
      .catch(() => {
        if (!cancelled) router.replace(`/sign-in?next=${encodeURIComponent(pathname)}`);
      });
    return () => {
      cancelled = true;
    };
  }, [pathname, router]);

  if (!authed) {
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
