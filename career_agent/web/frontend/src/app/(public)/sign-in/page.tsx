"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";

import Card from "@/components/ui/Card";
import { getAuthMe, googleStartUrl } from "@/lib/api";

function SignInContent() {
  const searchParams = useSearchParams();
  const next = searchParams.get("next") ?? "/dashboard";
  const [signedIn, setSignedIn] = useState(false);

  useEffect(() => {
    getAuthMe()
      .then(() => setSignedIn(true))
      .catch(() => setSignedIn(false));
  }, []);

  return (
    <div className="mx-auto w-full max-w-md px-4 py-16 sm:px-6">
      <Card>
        <h1 className="text-2xl font-semibold tracking-tight text-ink">Sign in</h1>
        <p className="mt-1 text-sm text-slate-500">
          {signedIn
            ? "You already have an active session."
            : "Continue with your Google account. You will be redirected to Google to authorize this application."}
        </p>
        <div className="mt-6">
          {signedIn ? (
            <Link
              href={next.startsWith("/") && !next.startsWith("//") ? next : "/dashboard"}
              className="inline-flex min-h-11 items-center justify-center rounded-lg bg-teal-600 px-5 py-2.5 text-sm font-semibold text-white transition-colors duration-150 hover:bg-teal-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600 focus-visible:ring-offset-2 focus-visible:ring-offset-paper"
            >
              Go to dashboard
            </Link>
          ) : (
            <a
              href={googleStartUrl(next)}
              className="inline-flex min-h-11 items-center justify-center rounded-lg bg-teal-600 px-5 py-2.5 text-sm font-semibold text-white transition-colors duration-150 hover:bg-teal-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600 focus-visible:ring-offset-2 focus-visible:ring-offset-paper"
            >
              Continue with Google
            </a>
          )}
        </div>
      </Card>
    </div>
  );
}

export default function SignInPage() {
  return (
    <Suspense
      fallback={
        <div role="status" className="mx-auto w-full max-w-md px-4 py-16 text-sm text-slate-500">
          Loading sign-in…
        </div>
      }
    >
      <SignInContent />
    </Suspense>
  );
}
