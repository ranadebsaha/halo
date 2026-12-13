"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import { Briefcase, ExternalLink } from "lucide-react";

import SectionShell from "@/components/SectionShell";
import SourceContextPanel from "@/components/SourceContextPanel";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import Field, { CONTROL_CLASSES } from "@/components/ui/Field";
import StatusChip from "@/components/ui/StatusChip";
import { addApplication, addOpportunity, discoverJobs, getJobsForYou, getReviewedProfile, matchJobs, type JobDiscovery, type JobsForYou } from "@/lib/api";
import type { ReviewedProfile } from "@/lib/profile";
import type { JobMatchResponse } from "@/lib/types";

// Build the resume summary the matcher runs on from the saved profile, so the
// user never pastes a resume again. A resume on file is noted, but the text
// below is the reviewed profile's own recorded fields.
function profileSummary(profile: ReviewedProfile): string {
  const lines: string[] = [];
  if (profile.full_name) lines.push(profile.full_name);
  if (profile.experience_level) lines.push(`Experience level: ${profile.experience_level}`);
  const skills = profile.skills.map((s) => s.value);
  if (skills.length) lines.push(`Skills: ${skills.join(", ")}`);
  if (profile.target_roles.length) lines.push(`Target roles: ${profile.target_roles.join(", ")}`);
  for (const entry of profile.experience) lines.push(`${entry.role} at ${entry.organization} (${entry.kind})`);
  for (const entry of profile.education) lines.push(`Education: ${entry.institution}${entry.degree ? `, ${entry.degree}` : ""}`);
  for (const project of profile.projects) lines.push(`Project: ${project.title}${project.technologies ? ` (${project.technologies})` : ""}`);
  return lines.join("\n");
}

export default function JobsPage() {
  const [forYou, setForYou] = useState<JobsForYou | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const [profile, setProfile] = useState<ReviewedProfile | null>(null);
  const [targetRole, setTargetRole] = useState("");
  const [jobDescriptions, setJobDescriptions] = useState("");
  const [sourceContext, setSourceContext] = useState("");
  const [result, setResult] = useState<JobMatchResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [appliedRole, setAppliedRole] = useState<string | null>(null);
  const [applyError, setApplyError] = useState<string | null>(null);
  const [searchRole, setSearchRole] = useState("");
  const [discovery, setDiscovery] = useState<JobDiscovery | null>(null);
  const [searchBusy, setSearchBusy] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [savedJobUrl, setSavedJobUrl] = useState<string | null>(null);
  const autoSearchedRef = useRef(false);

  // Jobs come to the user: once the goal is known, the live search runs by
  // itself. Nobody has to type a query or press search to see their jobs.
  useEffect(() => {
    if (!forYou || autoSearchedRef.current) return;
    autoSearchedRef.current = true;
    void onSearchJobs();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [forYou]);

  async function onSearchJobs() {
    setSearchError(null);
    setSearchBusy(true);
    try {
      setDiscovery(await discoverJobs(searchRole.trim() || undefined));
    } catch (err) {
      setSearchError(err instanceof Error ? err.message : "Job search failed.");
    } finally {
      setSearchBusy(false);
    }
  }

  async function onSaveJob(job: { title: string; url: string; source_host: string }) {
    setApplyError(null);
    try {
      await addOpportunity({
        title: job.title,
        organization: job.source_host,
        kind: "job",
        status: "open",
        url: job.url,
      });
      setSavedJobUrl(job.url);
    } catch (err) {
      setApplyError(err instanceof Error ? err.message : "Could not save this job.");
    }
  }

  async function onApply(family: string, organization = "Not specified") {
    setApplyError(null);
    try {
      await addApplication({ title: family, organization, status: "applied" });
      setAppliedRole(family);
    } catch (err) {
      setApplyError(err instanceof Error ? err.message : "Could not save this application.");
    }
  }

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const [jobs, reviewed] = await Promise.all([getJobsForYou(), getReviewedProfile().catch(() => null)]);
        if (cancelled) return;
        setForYou(jobs);
        setProfile(reviewed);
        setTargetRole((current) => current || jobs.basis.target_roles[0] || jobs.basis.goal || "");
        setSearchRole((current) => current || jobs.basis.goal || jobs.basis.target_roles[0] || "");
      } catch (err) {
        if (!cancelled) setLoadError(err instanceof Error ? err.message : "Could not load your jobs.");
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  async function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    if (!profile) return;
    setError(null);
    setBusy(true);
    try {
      const response = await matchJobs({
        resume_text: profileSummary(profile),
        target_role: targetRole,
        job_descriptions: jobDescriptions.split(/\n---\n|\n{2,}/).filter((jd) => jd.trim()),
        source_context: sourceContext,
      });
      setResult(response);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Request failed");
    } finally {
      setBusy(false);
    }
  }

  const basis = forYou?.basis;

  return (
    <SectionShell
      title="Jobs"
      description="Jobs you saved, ordered by your own profile — your recorded skills, target roles, and goal. No resume to paste again."
    >
      <Card aria-label="Live job search" className="flex flex-col gap-4 lg:col-span-2">
        <div>
          <h2 className="text-base font-semibold text-ink">Find live jobs for you</h2>
          <p className="mt-1 text-sm text-slate-500">
            Jobs come to you: this page searches the web by itself for your goal — official company
            career pages first, then government and job-board listings — and scores each one against
            your saved profile. You never type a query, paste job details, or add a resume: everything
            is read from your profile. Apply as many as you want; there is no limit.
          </p>
        </div>
        <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
          <div className="min-w-0 flex-1">
            <Field label="Your goal (jobs are searched for this automatically)">
              <input
                aria-label="Role to search"
                className={CONTROL_CLASSES}
                value={searchRole}
                placeholder="e.g. Software Engineering"
                onChange={(event) => setSearchRole(event.target.value)}
              />
            </Field>
          </div>
          <div className="shrink-0 sm:pb-0.5">
            <Button type="button" onClick={() => void onSearchJobs()} disabled={searchBusy}>
              {searchBusy ? "Searching the web…" : "Search again"}
            </Button>
          </div>
        </div>
        {searchBusy && !discovery && (
          <p role="status" className="text-sm text-slate-500">
            Searching live jobs for {searchRole || "your goal"}…
          </p>
        )}
        {searchError && (
          <p role="alert" className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
            {searchError}
          </p>
        )}
        {discovery && (
          <>
            <p className="text-xs text-slate-500">
              Searched: {discovery.queries.join(" · ")} — via {discovery.provider},{" "}
              {new Date(discovery.fetched_at).toLocaleString()}
            </p>
            {discovery.jobs.length === 0 ? (
              <p className="text-sm text-slate-500">
                No postings came back for this search. Try a broader role name above.
              </p>
            ) : (
              <ul className="flex flex-col gap-3" aria-label="Live job results">
                {discovery.jobs.map((job) => (
                  <li key={job.url} className="rounded-lg border border-slate-200 bg-paper px-4 py-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <a
                        href={job.url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex min-h-11 min-w-0 items-center gap-1 break-words text-sm font-semibold text-teal-800 underline hover:text-teal-900"
                      >
                        {job.title} <ExternalLink size={12} aria-hidden className="shrink-0" />
                      </a>
                      <StatusChip tone={job.match_percent >= 50 ? "positive" : "warning"}>
                        {job.skills_mentioned > 0 ? `${job.match_percent}% skill match` : "No skills named"}
                      </StatusChip>
                    </div>
                    <p className="mt-1 flex flex-wrap items-center gap-1.5 text-xs text-slate-500">
                      <StatusChip tone={job.source_kind === "official" ? "positive" : "neutral"}>
                        {job.source_kind === "official"
                          ? "Official career page"
                          : job.source_kind === "job_board"
                            ? "Job board"
                            : "Web listing"}
                      </StatusChip>
                      <span className="font-medium text-slate-700">{job.organization}</span>
                      <span>· {job.source_host}</span>
                      {job.published_date && <span>· Posted {job.published_date}</span>}
                    </p>
                    <p className="mt-2 rounded-lg bg-teal-50 px-3 py-2 text-xs font-medium text-teal-900">
                      How to apply: {job.apply_label}
                    </p>
                    {job.snippet && <p className="mt-2 break-words text-xs text-slate-600">{job.snippet}</p>}
                    <div className="mt-2 h-2 overflow-hidden rounded-full bg-slate-200" aria-hidden>
                      <div className="h-full rounded-full bg-teal-600" style={{ width: `${job.match_percent}%` }} />
                    </div>
                    {job.matched_skills.length > 0 && (
                      <p className="mt-2 flex flex-wrap items-center gap-1.5 text-xs text-slate-500">
                        <span className="font-semibold uppercase tracking-wide">You have</span>
                        {job.matched_skills.map((skill) => (
                          <StatusChip key={skill} tone="positive">{skill}</StatusChip>
                        ))}
                      </p>
                    )}
                    {job.missing_skills.length > 0 && (
                      <p className="mt-2 flex flex-wrap items-center gap-1.5 text-xs text-slate-500">
                        <span className="font-semibold uppercase tracking-wide">To build</span>
                        {job.missing_skills.map((skill) => (
                          <StatusChip key={skill} tone="warning">{skill}</StatusChip>
                        ))}
                      </p>
                    )}
                    <div className="mt-3 flex flex-wrap gap-2">
                      <a
                        href={job.apply_url}
                        {...(job.apply_kind === "email" ? {} : { target: "_blank", rel: "noreferrer" })}
                        className="inline-flex min-h-11 items-center rounded-lg bg-teal-600 px-4 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-teal-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600"
                      >
                        {job.apply_label}
                      </a>
                      <a
                        href={job.url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex min-h-11 items-center rounded-lg border border-slate-300 bg-card px-4 py-2.5 text-sm font-semibold text-ink transition-colors hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600"
                      >
                        View full posting
                      </a>
                      <Button type="button" variant="secondary" onClick={() => void onSaveJob(job)}>
                        {savedJobUrl === job.url ? "Saved" : "Save for later"}
                      </Button>
                      <Button type="button" onClick={() => void onApply(job.title, job.organization || job.source_host)}>
                        I applied — track it
                      </Button>
                    </div>
                  </li>
                ))}
              </ul>
            )}
            <p className="text-xs text-slate-500">{discovery.note}</p>
          </>
        )}
      </Card>

      {!loading && !loadError && forYou && forYou.suggestions.length > 0 && (
        <Card aria-label="Suggested roles" className="flex flex-col gap-4 lg:col-span-2">
          <div>
            <h2 className="text-base font-semibold text-ink">Suggested roles for you</h2>
            <p className="mt-1 text-sm text-slate-500">
              From your diagnostic, ranked by your model. The score is evidence coverage — the share of
              your own recorded skills that support the role — never a hiring or selection chance.
              These are roles to aim at, not live postings; check a real posting below before applying.
            </p>
          </div>
          <ol className="flex flex-col gap-3" aria-label="Suggested roles list">
            {forYou.suggestions.map((suggestion) => (
              <li key={suggestion.family} className="rounded-lg border border-slate-200 bg-paper px-4 py-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-sm font-semibold text-ink">
                    {suggestion.rank}. {suggestion.family}
                  </span>
                  <StatusChip tone={suggestion.match_percent >= 50 ? "positive" : "warning"}>
                    {suggestion.match_percent}% of your skills fit
                  </StatusChip>
                </div>
                <div
                  aria-hidden
                  className="mt-2 h-2 overflow-hidden rounded-full bg-slate-200"
                >
                  <div className="h-full rounded-full bg-teal-600" style={{ width: `${suggestion.match_percent}%` }} />
                </div>
                <p className="mt-2 text-xs text-slate-500">
                  {suggestion.matched_skills.length} of {suggestion.skills_total} recorded skills support this role
                  {suggestion.matched_skills.length > 0 ? `: ${suggestion.matched_skills.join(", ")}` : "."}
                </p>
                {suggestion.why.length > 0 && (
                  <ul className="mt-2 list-disc pl-5 text-xs text-slate-600">
                    {suggestion.why.map((reason, index) => (
                      <li key={index}>{reason}</li>
                    ))}
                  </ul>
                )}
                {suggestion.evidence_gaps.length > 0 && (
                  <p className="mt-2 text-xs text-slate-500">
                    <span className="font-semibold text-slate-600">Still to build:</span>{" "}
                    {suggestion.evidence_gaps.join(" ")}
                  </p>
                )}
                <div className="mt-3 flex flex-wrap gap-2">
                  <Button
                    type="button"
                    variant="secondary"
                    onClick={() => {
                      setTargetRole(suggestion.family);
                      document.getElementById("jd-checker")?.scrollIntoView({ behavior: "smooth" });
                    }}
                  >
                    Check a job description for this role
                  </Button>
                  <Link
                    href="/actions"
                    className="inline-flex min-h-11 items-center rounded-lg border border-slate-300 bg-card px-4 py-2.5 text-sm font-semibold text-ink transition-colors hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600"
                  >
                    Prepare for this role
                  </Link>
                  <Button type="button" onClick={() => void onApply(suggestion.family)}>
                    I applied — track it
                  </Button>
                </div>
              </li>
            ))}
          </ol>
          {applyError && <p role="alert" className="text-sm text-red-600">{applyError}</p>}
          {appliedRole && (
            <div aria-label="How to prepare" className="rounded-lg border border-teal-600/40 bg-teal-50 px-4 py-3">
              <h3 className="text-sm font-semibold text-ink">Saved as applied: {appliedRole}. How to prepare now</h3>
              <ol className="mt-2 list-decimal space-y-1 pl-5 text-sm text-slate-700">
                <li>
                  Work the preparation actions for this role:{" "}
                  <Link href="/actions" className="font-medium text-teal-800 underline">open preparation actions</Link>
                </li>
                <li>
                  Put your practice into the roadmap:{" "}
                  <Link href="/roadmap" className="font-medium text-teal-800 underline">open the roadmap</Link>
                </li>
                <li>
                  Schedule the preparation:{" "}
                  <Link href="/calendar" className="font-medium text-teal-800 underline">add it to your calendar</Link>
                </li>
                <li>
                  When a reply comes, track it in{" "}
                  <Link href="/activity" className="font-medium text-teal-800 underline">your activity tracker</Link>{" "}
                  and ask the assistant (top right) what to do this week.
                </li>
              </ol>
            </div>
          )}
        </Card>
      )}

      <Card aria-label="Jobs for you" className="flex flex-col gap-4 lg:col-span-2">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Briefcase size={18} aria-hidden className="text-teal-700" />
            <h2 className="text-base font-semibold text-ink">Jobs for you</h2>
          </div>
          {basis && (
            <StatusChip tone={basis.resume_on_file ? "positive" : "neutral"}>
              {basis.resume_on_file ? `Resume on file: ${basis.resume_file_name}` : "No resume — using your profile"}
            </StatusChip>
          )}
        </div>

        {loading ? (
          <p role="status" className="text-sm text-slate-500">Loading your jobs…</p>
        ) : loadError ? (
          <p role="alert" className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{loadError}</p>
        ) : !forYou || !basis ? null : (
          <>
            <div className="flex flex-col gap-2 text-sm">
              <p className="text-slate-600">
                {basis.profile_reviewed
                  ? "From your reviewed profile"
                  : "Your profile is not reviewed yet, so this uses whatever is saved so far."}{" "}
                <Link href="/profile" className="font-medium text-teal-700 underline hover:text-teal-800">Open your profile</Link>
              </p>
              <div className="flex flex-wrap items-center gap-1.5">
                <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">Interests</span>
                {basis.target_roles.length === 0 && !basis.goal ? (
                  <span className="text-xs text-slate-500">
                    None recorded —{" "}
                    <Link href="/targets" className="font-medium text-teal-700 underline hover:text-teal-800">set a target role</Link>
                  </span>
                ) : (
                  [...basis.target_roles, ...(basis.goal && !basis.target_roles.includes(basis.goal) ? [basis.goal] : [])].map((role) => (
                    <StatusChip key={role} tone="positive">{role}</StatusChip>
                  ))
                )}
              </div>
              <div className="flex flex-wrap items-center gap-1.5">
                <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">Skills</span>
                {basis.skills.length === 0 ? (
                  <span className="text-xs text-slate-500">No skills recorded yet — add them in your profile setup.</span>
                ) : (
                  basis.skills.map((skill) => (
                    <StatusChip key={skill} tone="neutral">{skill}</StatusChip>
                  ))
                )}
              </div>
            </div>

            {forYou.jobs.length === 0 ? (
              <div className="rounded-lg border border-slate-200 bg-paper px-3 py-3">
                <p className="text-sm text-slate-600">
                  No saved jobs yet. Jobs appear here from the opportunities you save — nothing is fetched
                  from job boards or invented.
                </p>
                <Link
                  href="/activity"
                  className="mt-2 inline-flex min-h-11 items-center text-sm font-semibold text-teal-700 underline hover:text-teal-800"
                >
                  Open the activity tracker to save an opportunity
                </Link>
              </div>
            ) : (
              <ul className="flex flex-col gap-2" aria-label="Jobs for you list">
                {forYou.jobs.map((job) => (
                  <li key={job.id} className="rounded-lg border border-slate-200 bg-paper px-3 py-3">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="min-w-0 break-words text-sm font-semibold text-ink">{job.title}</span>
                      <StatusChip tone="neutral">{job.kind}</StatusChip>
                      <StatusChip tone={job.status === "applied" ? "positive" : "neutral"}>{job.status}</StatusChip>
                      {job.score > 0 && <StatusChip tone="positive">Matches your profile</StatusChip>}
                    </div>
                    <p className="mt-1 text-xs text-slate-500">
                      {[job.organization, job.date].filter(Boolean).join(" · ") || "Organization not recorded"}
                    </p>
                    {job.note && <p className="mt-1 break-words text-xs text-slate-600">{job.note}</p>}
                    {(job.matched_interests.length > 0 || job.matched_skills.length > 0 || job.matched_companies.length > 0) && (
                      <p className="mt-2 flex flex-wrap items-center gap-1.5 text-xs text-slate-500">
                        <span className="font-semibold uppercase tracking-wide">Why here</span>
                        {[...job.matched_interests, ...job.matched_companies, ...job.matched_skills].map((match) => (
                          <StatusChip key={match} tone="positive">{match}</StatusChip>
                        ))}
                      </p>
                    )}
                    <p className="mt-2 flex flex-wrap items-center gap-3 text-xs">
                      {job.url && (
                        <a href={job.url} target="_blank" rel="noreferrer" className="inline-flex min-h-11 items-center gap-1 font-medium text-teal-700 underline hover:text-teal-800">
                          Open posting <ExternalLink size={12} aria-hidden />
                        </a>
                      )}
                      {job.source_url && job.source_title && (
                        <a href={job.source_url} target="_blank" rel="noreferrer" className="inline-flex min-h-11 items-center gap-1 font-medium text-teal-700 underline hover:text-teal-800">
                          {job.source_title} <ExternalLink size={12} aria-hidden />
                        </a>
                      )}
                    </p>
                  </li>
                ))}
              </ul>
            )}
            <p className="text-xs text-slate-500">{forYou.note}</p>
          </>
        )}
      </Card>

      <Card aria-label="Check a job description" className="lg:col-span-2">
        <div id="jd-checker" className="scroll-mt-24">
        <h2 className="text-base font-semibold text-ink">Check a job description against your profile</h2>
        <p className="mt-1 text-sm text-slate-500">
          Paste a job description and see the exact skill gaps against your saved profile. Your resume is
          never asked for again — the check runs on your reviewed profile
          {basis?.resume_on_file ? " and the resume already on file" : ""}.
        </p>
        {!profile || !profileSummary(profile).trim() ? (
          <p className="mt-3 text-sm text-slate-500">
            No profile on record yet.{" "}
            <Link href="/onboarding" className="font-medium text-teal-700 underline hover:text-teal-800">Set up your profile</Link>{" "}
            and this check will use it automatically.
          </p>
        ) : (
          <form onSubmit={onSubmit} className="mt-4 flex flex-col gap-4">
            <Field label="Target role">
              <input
                aria-label="Target role"
                className={CONTROL_CLASSES}
                value={targetRole}
                onChange={(event) => setTargetRole(event.target.value)}
              />
            </Field>
            <Field label="Job descriptions" hint="Separate multiple JDs with a blank line.">
              <textarea
                aria-label="Job descriptions"
                className={CONTROL_CLASSES}
                rows={5}
                value={jobDescriptions}
                onChange={(event) => setJobDescriptions(event.target.value)}
              />
            </Field>
            <SourceContextPanel value={sourceContext} onChange={setSourceContext} />
            <Button
              type="submit"
              disabled={busy || !targetRole.trim() || !jobDescriptions.trim() || !sourceContext.trim()}
            >
              {busy ? "Matching…" : "Match jobs"}
            </Button>
            {error && <p role="alert" className="text-sm text-red-600">{error}</p>}
          </form>
        )}
        </div>
      </Card>

      <Card aria-label="Match results" className="flex flex-col gap-4 lg:col-span-2">
        <h2 className="text-sm font-semibold text-ink">Skill gaps &amp; supplied resources</h2>
        {!result && <p className="text-sm text-slate-500">Results appear here.</p>}
        {result && (
          <>
            {result.gaps.length === 0 ? (
              <p className="text-sm text-slate-500">No gaps were returned for this check.</p>
            ) : (
              <ul className="space-y-2">
                {result.gaps.map((gap, index) => (
                  <li key={index} className="rounded-lg bg-slate-50 px-4 py-2 text-sm">
                    <span className="font-semibold text-ink">{gap.skill}</span>
                    <span className="mt-1 block text-slate-500">{gap.evidence}</span>
                  </li>
                ))}
              </ul>
            )}
            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">Supplied resources</h3>
              {result.resources.length === 0 ? (
                <p className="mt-2 text-sm text-slate-500">No resources were supplied for this check.</p>
              ) : (
                <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-ink">
                  {result.resources.map((resource, index) => (
                    <li key={index}>{resource}</li>
                  ))}
                </ul>
              )}
            </div>
          </>
        )}
      </Card>
    </SectionShell>
  );
}
