"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";

import { useEffect, useState } from "react";

import { ArrowRight, Pencil, ShieldCheck, TriangleAlert } from "lucide-react";

import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import Field from "@/components/ui/Field";
import StatusChip from "@/components/ui/StatusChip";
import ConfirmButton from "@/components/setup/ConfirmButton";
import { deleteAccount, deleteCareerProfile, getAuthMe, getReviewedProfile } from "@/lib/api";
import { formatRecordedDate } from "@/lib/careerMap";
import type { ReviewedProfile } from "@/lib/profile";

// Task 15/16: the Profile page shows the reviewed profile with an Edit profile
// action, plus two clearly distinct destructive actions: Delete career profile
// (typed confirmation, one server transaction, account and sign-in preserved,
// onboarding reset) and Delete account (separate full erasure via
// DELETE /api/records/me).

const CAREER_DELETE_CONFIRMATION = "DELETE MY CAREER PROFILE";

const CAREER_DELETE_SCOPE = [
  "Resume metadata and all resume extraction runs/drafts",
  "Profile draft and the reviewed profile (education, experience, internships, skills, projects, certifications, achievements, profile links)",
  "Targets, companies, preferences, work mode, and preferred locations",
  "Diagnostic attempts and roadmap/derived recommendations",
  "Applications, opportunities, events, saved sources, mail-triage records, and social drafts",
];
export default function ProfilePage() {
  const router = useRouter();
  const [me, setMe] = useState<{ name: string; email: string } | null>(null);
  const [profile, setProfile] = useState<ReviewedProfile | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [confirmText, setConfirmText] = useState("");
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);
  const [accountDeleting, setAccountDeleting] = useState(false);
  const [accountError, setAccountError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        const [meValue, profileValue] = await Promise.all([getAuthMe(), getReviewedProfile()]);
        if (!cancelled) {
          setMe(meValue);
          setProfile(profileValue);
        }
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : "Could not load your profile.");
      }
    }
    load();
    return () => {
      cancelled = true;
    };
  }, []);

  async function onDeleteCareerProfile() {
    if (confirmText !== CAREER_DELETE_CONFIRMATION || deleting) return;
    setDeleting(true);
    setDeleteError(null);
    try {
      await deleteCareerProfile(confirmText);
      router.replace("/onboarding"); // fresh setup after the server-side reset
    } catch (err) {
      setDeleteError(err instanceof Error ? err.message : "Career profile deletion failed; nothing was deleted.");
      setDeleting(false);
    }
  }

  async function onDeleteAccount() {
    if (accountDeleting) return;
    setAccountDeleting(true);
    setAccountError(null);
    try {
      await deleteAccount();
      router.replace("/");
    } catch (err) {
      setAccountError(err instanceof Error ? err.message : "Account deletion failed.");
      setAccountDeleting(false);
    }
  }

  if (error) {
    return (
      <main className="mx-auto w-full max-w-3xl px-4 py-8 sm:px-6">
        <h1 className="text-2xl font-semibold tracking-tight text-ink">Profile</h1>
        <Card className="mt-6">
          <p role="alert" className="text-sm text-red-600">{error}</p>
        </Card>
      </main>
    );
  }

  if (!me || !profile) {
    return (
      <main className="mx-auto w-full max-w-3xl px-4 py-8 sm:px-6">
        <h1 className="text-2xl font-semibold tracking-tight text-ink">Profile</h1>
        <p role="status" className="mt-4 text-sm text-slate-500">Loading your profile…</p>
      </main>
    );
  }

  const rows: [string, string][] = [
    ["Name", me.name],
    ["Email", me.email],
    ["Full name", profile.full_name ?? "Not set"],
    ["Current location", profile.location ?? "Not set"],
    ["Experience level", profile.experience_level ?? "Not set"],
    ["Career goal", profile.goal ?? "Not set"],
    ["Work mode", profile.work_mode ?? "Not set"],
  ];

  return (
    <main className="mx-auto w-full max-w-3xl px-4 py-8 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-ink">Profile</h1>
          <p className="mt-1 text-sm text-slate-500">
            Your reviewed profile. Every value below was reviewed and confirmed by you.
          </p>
        </div>
        <Link
          href="/onboarding"
          className="inline-flex min-h-11 items-center gap-2 rounded-lg bg-teal-600 px-4 py-2.5 text-sm font-semibold text-white transition-colors duration-150 hover:bg-teal-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600 focus-visible:ring-offset-2 focus-visible:ring-offset-paper"
        >
          <Pencil size={16} aria-hidden />
          Edit profile
        </Link>
      </div>

      <div className="mt-6 flex flex-col gap-6">
        <Card aria-label="Account and profile details">
          <dl className="grid gap-x-6 gap-y-3 sm:grid-cols-2">
            {rows.map(([label, value]) => (
              <div key={label}>
                <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</dt>
                <dd className="mt-0.5 break-words text-sm font-medium text-ink">{value}</dd>
              </div>
            ))}
          </dl>
          {profile.reviewed_at && (
            <p className="mt-4 flex flex-wrap items-center gap-2 text-xs text-slate-500">
              <StatusChip tone="positive">Reviewed by you</StatusChip>
              on {formatRecordedDate(profile.reviewed_at)}
            </p>
          )}
          {profile.resume && (
            <p className="mt-2 text-xs text-slate-500">
              Resume on file: {profile.resume.file_name} — {profile.resume.extraction_status === "extracted" ? "extracted; only structured fields and metadata are kept" : "metadata only"}.
            </p>
          )}
        </Card>

        <Card aria-label="Reviewed profile sections">
          <h2 className="text-base font-semibold text-ink">Reviewed details</h2>
          <dl className="mt-3 grid gap-x-6 gap-y-3 sm:grid-cols-2">
            <Detail label="Target roles" value={profile.target_roles.join(", ") || "Not set"} />
            <Detail label="Target companies" value={profile.target_companies.join(", ") || "Not set"} />
            <Detail label="Preferred locations" value={profile.preferred_locations.map((l) => l.value).join(", ") || "Not set"} />
            <Detail label="Skills" value={profile.skills.map((s) => s.value).join(", ") || "Not set"} />
            <Detail label="Education" value={profile.education.map((e) => `${e.institution}${e.degree ? ` (${e.degree})` : ""}`).join("; ") || "Not set"} />
            <Detail
              label="Experience"
              value={profile.experience.map((e) => `${e.role} · ${e.organization}`).join("; ") || "None (fresher is valid)"}
            />
            <Detail label="Projects" value={profile.projects.map((p) => p.title).join("; ") || "Not set"} />
            <Detail label="Certifications" value={profile.certifications.map((c) => c.title).join("; ") || "Not set"} />
            <Detail label="Achievements" value={profile.achievements.map((a) => a.title).join("; ") || "Not set"} />
            <Detail label="Profile links" value={profile.links.map((l) => `${l.label}: ${l.url}`).join("; ") || "Not set"} />
          </dl>
          <p className="mt-4 flex items-start gap-2 text-xs text-slate-500">
            <ShieldCheck size={15} aria-hidden className="mt-0.5 shrink-0 text-teal-700" />
            Privacy: your records stay in this private app&apos;s local database and are only sent to the
            model when you explicitly run a tool. <StatusChip tone="neutral">Sign out is in the account menu</StatusChip>
          </p>
        </Card>

        <Card aria-label="Related flows">
          <h2 className="text-base font-semibold text-ink">Related</h2>
          <ul className="mt-3 flex flex-col gap-2">
            <li>
              <Link
                href="/targets"
                className="flex min-h-11 items-center justify-between gap-2 rounded-lg border border-slate-200 bg-paper px-3 text-sm font-medium text-ink transition-colors duration-150 hover:border-teal-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600/30"
              >
                Target workspace (roles & companies)
                <ArrowRight size={16} aria-hidden />
              </Link>
            </li>
            <li>
              <Link
                href="/onboarding"
                className="flex min-h-11 items-center justify-between gap-2 rounded-lg border border-slate-200 bg-paper px-3 text-sm font-medium text-ink transition-colors duration-150 hover:border-teal-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600/30"
              >
                Reopen profile setup editor
                <ArrowRight size={16} aria-hidden />
              </Link>
            </li>
          </ul>
        </Card>

        <Card aria-label="Delete career profile">
          <h2 className="text-base font-semibold text-ink">Delete career profile</h2>
          <p className="mt-1 text-sm text-slate-500">
            This removes your career data only — not your account. It is separate from Delete account below.
            The following will be permanently removed in one transaction:
          </p>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-slate-600">
            {CAREER_DELETE_SCOPE.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
          <p className="mt-2 text-sm text-slate-500">
            Kept: your Google-linked account, sign-in session, and the minimum account record. You stay signed in and
            are routed into fresh profile setup. No raw resume file is stored, so no external file cleanup is needed.
          </p>
          <div className="mt-3">
            <Field
              label={`Type ${CAREER_DELETE_CONFIRMATION} to enable deletion`}
            >
              <input
                aria-label="Career profile deletion confirmation"
                type="text"
                value={confirmText}
                onChange={(event) => setConfirmText(event.target.value)}
                className="w-full rounded-lg border border-slate-300 bg-card p-3 text-sm text-ink focus:border-red-600 focus:outline-none focus-visible:ring-2 focus-visible:ring-red-600/30"
                autoComplete="off"
              />
            </Field>
          </div>
          <div className="mt-3">
            <Button
              variant="destructive"
              onClick={onDeleteCareerProfile}
              disabled={confirmText !== CAREER_DELETE_CONFIRMATION || deleting}
            >
              <TriangleAlert size={16} aria-hidden />
              {deleting ? "Deleting career profile…" : "Delete my career profile"}
            </Button>
          </div>
          {deleteError && (
            <p role="alert" className="mt-2 text-sm text-red-600">{deleteError}</p>
          )}
        </Card>

        <Card aria-label="Delete account">
          <h2 className="text-base font-semibold text-red-700">Delete account</h2>
          <p className="mt-1 text-sm text-slate-500">
            A separate, full-erasure action: it deletes your account, sessions, and every record you own — not just the
            career profile. This cannot be undone.
          </p>
          <div className="mt-3">
            <ConfirmButton
              label="Delete account"
              confirmLabel="Click again to permanently delete the account"
              onConfirm={onDeleteAccount}
            />
          </div>
          {accountError && (
            <p role="alert" className="mt-2 text-sm text-red-600">{accountError}</p>
          )}
          {accountDeleting && !accountError && (
            <p role="status" className="mt-2 text-sm text-slate-500">Deleting account…</p>
          )}
        </Card>
      </div>
    </main>
  );
}

function Detail({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</dt>
      <dd className="mt-0.5 text-sm font-medium break-words text-ink">{value}</dd>
    </div>
  );
}
