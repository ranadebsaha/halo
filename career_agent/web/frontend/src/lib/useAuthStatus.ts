"use client";

import { useEffect, useState } from "react";

import { getAuthMe } from "@/lib/api";

export interface AuthProfile {
  name: string;
  email: string;
}

export type AuthStatus = "loading" | "signed-in" | "signed-out";

// Single source of truth for the public auth state: the authoritative backend
// session via GET /api/auth/me with credentials included. No localStorage
// identity is consulted anywhere.
export function useAuthStatus(): { status: AuthStatus; profile: AuthProfile | null } {
  const [status, setStatus] = useState<AuthStatus>("loading");
  const [profile, setProfile] = useState<AuthProfile | null>(null);

  useEffect(() => {
    let cancelled = false;
    getAuthMe()
      .then((me) => {
        if (!cancelled) {
          setProfile(me);
          setStatus("signed-in");
        }
      })
      .catch(() => {
        if (!cancelled) {
          setProfile(null);
          setStatus("signed-out");
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return { status, profile };
}
