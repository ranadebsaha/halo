"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import { ClipboardList, History } from "lucide-react";

import SectionShell from "@/components/SectionShell";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import Field, { CONTROL_CLASSES } from "@/components/ui/Field";
import StatusChip from "@/components/ui/StatusChip";
import { listDiagnosticAttempts, listTargets, saveDiagnosticAttempt } from "@/lib/api";
import type { DiagnosticAttempt, TargetRecord } from "@/lib/api";

// Deterministic local question templates. They interpolate only the candidate's
// own saved role name — no job/company-specific facts are invented.
function questionsFor(role: string): string[] {
  return [
    `Describe a time you debugged a ${role} task with no clear cause. What was your process?`,
    `A ${role} task is blocked on a decision you do not own. What do you do in the first 24 hours?`,
    `Explain a ${role} concept you recently learned to someone non-technical.`,
    `Your ${role} work is criticized in review. Walk through how you respond.`,
    `Plan your next two weeks of preparation for a ${role} role using only resources you already have.`,
  ];
}

const DETAIL_THRESHOLD = 40;

interface Assessment {
  role: string;
  answered: number;
  detailed: number;
  total: number;
  score: number;
  isRevision: boolean;
}

// Transparent local mock scoring — the exact rules are shown to the user.
function assess(role: string, answers: Record<string, string>, priorAttempts: number): Assessment {
  const questions = questionsFor(role);
  const values = questions.map((_, i) => (answers[`q${i + 1}`] ?? "").trim());
  const answered = values.filter(Boolean).length;
  const detailed = values.filter((v) => v.length >= DETAIL_THRESHOLD).length;
  const score = Math.round(70 * (answered / questions.length) + 30 * (detailed / questions.length));
  return { role, answered, detailed, total: questions.length, score, isRevision: priorAttempts > 0 };
}

export default function ResumeDiagnosticPage() {
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [roles, setRoles] = useState<string[]>([]);
  const [attempts, setAttempts] = useState<DiagnosticAttempt[]>([]);
  const [role, setRole] = useState("");
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [assessment, setAssessment] = useState<Assessment | null>(null);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        const [targets, prior] = await Promise.all([listTargets(), listDiagnosticAttempts()]);
        if (cancelled) return;
        const savedRoles = targets.filter((t: TargetRecord) => t.kind === "role").map((t: TargetRecord) => t.value);
        setRoles(savedRoles);
        setAttempts(prior);
        setRole((current) => current || savedRoles[0] || "");
      } catch (err) {
        if (!cancelled) setLoadError(err instanceof Error ? err.message : "Could not load your saved targets.");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    load();
    return () => {
      cancelled = true;
    };
  }, []);

  const questions = useMemo(() => (role ? questionsFor(role) : []), [role]);

  function setAnswer(key: string, value: string) {
    setAnswers((prev) => ({ ...prev, [key]: value }));
    setErrors((prev) => ({ ...prev, [key]: "" }));
  }

  async function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    const newErrors: Record<string, string> = {};
    questions.forEach((_, i) => {
      if (!(answers[`q${i + 1}`] ?? "").trim()) newErrors[`q${i + 1}`] = "Please answer this scenario before submitting.";
    });
    setErrors(newErrors);
    if (Object.keys(newErrors).length > 0) return;

    setError(null);
    setBusy(true);
    try {
      const priorForRole = attempts.filter((a) => a.role === role).length;
      await saveDiagnosticAttempt({ role, answers });
      const [prior] = await Promise.all([listDiagnosticAttempts()]);
      setAttempts(prior);
      setAssessment(assess(role, answers, priorForRole));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save your diagnostic attempt.");
    } finally {
      setBusy(false);
    }
  }

  if (loading) {
    return (
      <SectionShell title="Resume Diagnostic" description="Loading your saved targets…">
        <p role="status" className="text-sm text-slate-500">Loading…</p>
      </SectionShell>
    );
  }

  return (
    <SectionShell
      title="Resume Diagnostic"
      description="Answer a few scenario questions for one of your saved target roles. The assessment is a deterministic local mock — not model judgement."
    >
      {loadError && (
        <Card>
          <p role="alert" className="text-sm text-red-600">{loadError}</p>
        </Card>
      )}

      {roles.length === 0 ? (
        <Card aria-label="No target roles yet">
          <h2 className="text-base font-semibold text-ink">Choose a target role first</h2>
          <p className="mt-2 text-sm text-slate-500">
            The diagnostic uses one of your saved target roles. Add at least one role in the Target Workspace.
          </p>
          <Link
            href="/targets"
            className="mt-4 inline-flex min-h-11 items-center justify-center rounded-lg bg-teal-600 px-4 py-2.5 text-sm font-semibold text-white transition-colors duration-150 hover:bg-teal-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600 focus-visible:ring-offset-2 focus-visible:ring-offset-paper"
          >
            Go to Target Workspace
          </Link>
        </Card>
      ) : (
        <>
          <Card aria-label="Diagnostic form">
            <div className="flex items-center gap-2">
              <ClipboardList size={18} aria-hidden className="text-teal-700" />
              <h2 className="text-base font-semibold text-ink">Scenario diagnostic</h2>
              <StatusChip tone="warning">Local mock assessment</StatusChip>
            </div>
            <form onSubmit={onSubmit} className="mt-4 flex flex-col gap-4">
              <Field label="Target role" hint="Uses one of your saved target roles.">
                <select
                  aria-label="Target role"
                  className={CONTROL_CLASSES}
                  value={role}
                  onChange={(e) => {
                    setRole(e.target.value);
                    setAssessment(null);
                    setAnswers({});
                    setErrors({});
                  }}
                >
                  {roles.map((r) => (
                    <option key={r} value={r}>
                      {r}
                    </option>
                  ))}
                </select>
              </Field>
              {questions.map((question, index) => {
                const key = `q${index + 1}`;
                return (
                  <Field key={key} label={`Scenario ${index + 1} of ${questions.length}`} error={errors[key] || null}>
                    <p className="mb-1 text-sm text-slate-600">{question}</p>
                    <textarea
                      aria-label={`Answer for scenario ${index + 1}`}
                      className={CONTROL_CLASSES}
                      rows={3}
                      value={answers[key] ?? ""}
                      onChange={(e) => setAnswer(key, e.target.value)}
                    />
                  </Field>
                );
              })}
              <div className="flex items-center gap-3">
                <Button type="submit" disabled={busy}>
                  {busy ? "Saving…" : "Submit answers"}
                </Button>
                {assessment && <StatusChip tone="positive">Attempt saved</StatusChip>}
              </div>
              {error && <p role="alert" className="text-sm text-red-600">{error}</p>}
            </form>
          </Card>

          {assessment && (
            <Card aria-label="Practice assessment result">
              <h2 className="text-base font-semibold text-ink">Practice completion score: {assessment.score}/100</h2>
              <p className="mt-1 text-sm text-slate-500">
                Local mock practice assessment — deterministic rules, not a model judgement, hiring
                likelihood, or real job-readiness score.
              </p>
              <ul className="mt-3 flex flex-col gap-1 text-sm text-ink" aria-label="Score dimensions">
                <li>Answered scenarios: {assessment.answered}/{assessment.total} (70% of score)</li>
                <li>Detailed responses (at least {DETAIL_THRESHOLD} characters): {assessment.detailed}/{assessment.total} (30% of score)</li>
                <li>Attempt type: {assessment.isRevision ? "revision of an earlier attempt" : "first attempt"}</li>
              </ul>
              <p className="mt-3 text-sm text-slate-600">
                Revise any answer above and submit again to save a new attempt.
              </p>
            </Card>
          )}
        </>
      )}

      <Card aria-label="Prior attempts">
        <div className="flex items-center gap-2">
          <History size={18} aria-hidden className="text-teal-700" />
          <h2 className="text-base font-semibold text-ink">Prior attempts</h2>
        </div>
        {attempts.length === 0 ? (
          <p className="mt-2 text-sm text-slate-500">No saved attempts yet.</p>
        ) : (
          <ul className="mt-3 flex flex-col gap-2">
            {attempts.map((attempt) => (
              <li key={attempt.id} className="rounded-lg border border-slate-200 bg-paper px-3 py-2 text-sm">
                <span className="font-semibold text-ink">{attempt.role}</span>
                <span className="ml-2 text-xs text-slate-500">{attempt.created_at}</span>
                <span className="ml-2 text-xs text-slate-500">{Object.keys(attempt.answers).length} answers saved</span>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </SectionShell>
  );
}
