"use client";

import { useState } from "react";

import SectionShell from "@/components/SectionShell";
import SourceContextPanel from "@/components/SourceContextPanel";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import Field, { CONTROL_CLASSES } from "@/components/ui/Field";
import { matchJobs } from "@/lib/api";
import type { JobMatchResponse } from "@/lib/types";

export default function JobsPage() {
  const [resumeText, setResumeText] = useState("");
  const [targetRole, setTargetRole] = useState("");
  const [jobDescriptions, setJobDescriptions] = useState("");
  const [sourceContext, setSourceContext] = useState("");
  const [result, setResult] = useState<JobMatchResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const response = await matchJobs({
        resume_text: resumeText,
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

  return (
    <SectionShell
      title="Job Match"
      description="Match a resume against supplied private, startup, or graduate job descriptions and list exact skill gaps."
    >
      <Card>
        <form onSubmit={onSubmit} className="flex flex-col gap-4">
          <Field label="Resume text">
            <textarea
              aria-label="Resume text"
              className={CONTROL_CLASSES}
              rows={5}
              value={resumeText}
              onChange={(event) => setResumeText(event.target.value)}
            />
          </Field>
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
            disabled={busy || !resumeText.trim() || !targetRole.trim() || !jobDescriptions.trim() || !sourceContext.trim()}
          >
            {busy ? "Matching…" : "Match jobs"}
          </Button>
          {error && <p role="alert" className="text-sm text-red-600">{error}</p>}
        </form>
      </Card>
      <Card aria-label="Match results" className="flex flex-col gap-4">
        <h2 className="text-sm font-semibold text-ink">Skill gaps &amp; supplied resources</h2>
        {!result && <p className="text-sm text-slate-500">Results appear here.</p>}
        {result && (
          <>
            <ul className="space-y-2">
              {result.gaps.map((gap, index) => (
                <li key={index} className="rounded-lg bg-slate-50 px-4 py-2 text-sm">
                  <span className="font-semibold text-ink">{gap.skill}</span>
                  <span className="mt-1 block text-slate-500">{gap.evidence}</span>
                </li>
              ))}
            </ul>
            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">Supplied resources</h3>
              <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-ink">
                {result.resources.map((resource, index) => (
                  <li key={index}>{resource}</li>
                ))}
              </ul>
            </div>
          </>
        )}
      </Card>
    </SectionShell>
  );
}
