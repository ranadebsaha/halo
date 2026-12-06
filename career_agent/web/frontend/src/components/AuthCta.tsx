"use client";

import Link from "next/link";

import { useAuthStatus } from "@/lib/useAuthStatus";

const CTA_CLASSES =
  "inline-flex min-h-11 items-center justify-center rounded-lg bg-teal-600 px-5 py-2.5 text-sm font-semibold text-white transition-colors duration-150 hover:bg-teal-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600 focus-visible:ring-offset-2 focus-visible:ring-offset-paper";

// Shared primary CTA for public surfaces. Signed out: "Get started" -> /sign-in.
// Signed in: "Get started" -> /dashboard. While the backend session is being
// verified, a disabled placeholder is shown — never a misleading identity or a
// broken link.
export default function AuthCta() {
  const { status } = useAuthStatus();

  if (status === "loading") {
    return (
      <span role="status" aria-busy="true" className={`${CTA_CLASSES} cursor-wait opacity-70`}>
        Get started
      </span>
    );
  }

  return (
    <Link href={status === "signed-in" ? "/dashboard" : "/sign-in"} className={CTA_CLASSES}>
      Get started
    </Link>
  );
}
