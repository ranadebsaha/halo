"use client";

import Link from "next/link";

import { useEffect, useState } from "react";

import { ClipboardList, History, ShieldCheck } from "lucide-react";

import SectionShell from "@/components/SectionShell";

import Button from "@/components/ui/Button";

import Card from "@/components/ui/Card";

import Field, { CONTROL_CLASSES } from "@/components/ui/Field";

import StatusChip from "@/components/ui/StatusChip";

import ConfirmButton from "@/components/setup/ConfirmButton";

import {
  completeDiagnosticSession,
  confirmDiagnosticGoal,
  deleteDiagnosticSession,
  getReviewedProfile,
  listDiagnosticAttempts,
  listDiagnosticSessions,
  listTargets,
  startDiagnosticSession,
  submitDiagnosticAnswer,
} from "@/lib/api";

import type { DiagnosticAttempt, TargetRecord } from "@/lib/api";

import type { ReviewedProfile } from "@/lib/profile";

import {
  DIMENSION_LEVEL_LABELS,
  type DiagnosticMode,
  type DiagnosticSessionDetail,
  type DiagnosticSessionSummary,
} from "@/lib/diagnostic";

const MODE_OPTIONS: { value: DiagnosticMode; title: string; hint: string }[] = [
  {
    value: "career_discovery",
    title: "Help me choose a career goal",
    hint: "Answer 5-10 adaptive questions; you then review ranked career paths and confirm one as your goal.",
  },
  {
    value: "goal_diagnostic",
    title: "I already have a target role",
    hint: "Answer 5-10 adaptive questions about one of your saved target roles.",
  },
];

export default function ResumeDiagnosticPage() {
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [profile, setProfile] = useState<ReviewedProfile | null>(null);
  const [roles, setRoles] = useState<string[]>([]);
  const [sessions, setSessions] = useState<DiagnosticSessionSummary[]>([]);
  const [attempts, setAttempts] = useState<DiagnosticAttempt[]>([]);

  const [mode, setMode] = useState<DiagnosticMode | "">("");
  const [role, setRole] = useState("");
  const [session, setSession] = useState<DiagnosticSessionDetail | null>(null);
  const [answer, setAnswer] = useState("");
  const [answerError, setAnswerError] = useState<string | null>(null);
  const [integrity, setIntegrity] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [confirmingPath, setConfirmingPath] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        const [profileData, targets, priorSessions, priorAttempts] = await Promise.all([
          getReviewedProfile(),
          listTargets(),
          listDiagnosticSessions(),
          listDiagnosticAttempts(),
        ]);
        if (cancelled) return;
        setProfile(profileData);
        setRoles(targets.filter((t: TargetRecord) => t.kind === "role").map((t: TargetRecord) => t.value));
        setSessions(priorSessions);
        setAttempts(priorAttempts);
        setRole((current) => current || targets.filter((t: TargetRecord) => t.kind === "role")[0]?.value || "");
      } catch (err) {
        if (!cancelled) setLoadError(err instanceof Error ? err.message : "Could not load your diagnostic workspace.");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    load();
    return () => {
      cancelled = true;
    };
  }, []);

  async function refreshSessions() {
    setSessions(await listDiagnosticSessions());
  }

  async function onStart(event: React.FormEvent) {
    event.preventDefault();
    if (!mode) return;
    setError(null);
    setNotice(null);
    setBusy(true);
    try {
      const started = await startDiagnosticSession({
        mode,
        target_role: mode === "goal_diagnostic" ? role : undefined,
      });
      setSession(started);
      setAnswer("");
      setAnswerError(null);
      setIntegrity(false);
      setConfirmingPath(null);
      await refreshSessions();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not start the diagnostic.");
    } finally {
      setBusy(false);
    }
  }

  async function onSubmitAnswer(event: React.FormEvent) {
    event.preventDefault();
    if (!session?.next_question) return;
    if (!answer.trim()) {
      setAnswerError("Please write an answer before continuing.");
      return;
    }
    setAnswerError(null);
    setError(null);
    setBusy(true);
    try {
      const updated = await submitDiagnosticAnswer(session.id, { question_id: session.next_question.question_id, answer });
      setSession(updated);
      setAnswer("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save your answer.");
    } finally {
      setBusy(false);
    }
  }

  async function onComplete() {
    if (!session) return;
    setError(null);
    setNotice(null);
    setBusy(true);
    try {
      const done = await completeDiagnosticSession(session.id);
      setSession(done);
      setIntegrity(false);
      await refreshSessions();
      await Promise.all([listDiagnosticAttempts()]).then(([a]) => setAttempts(a));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not complete the diagnostic.");
    } finally {
      setBusy(false);
    }
  }

  async function onConfirmGoal(path: string) {
    if (!session) return;
    setConfirmingPath(path);
    setError(null);
    setNotice(null);
    try {
      const updated = await confirmDiagnosticGoal(session.id, path);
      setSession(updated);
      setNotice(`"${path}" is now saved as your active goal (target role). Review or change it any time in the Target Workspace.`);
      await refreshSessions();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not confirm the goal.");
    } finally {
      setConfirmingPath(null);
    }
  }

  async function onDeleteSession(id: number) {
    setError(null);
    try {
      await deleteDiagnosticSession(id);
      if (session?.id === id) setSession(null);
      await refreshSessions();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete the session.");
    }
  }

  if (loading) {
    return (
      <SectionShell title="Adaptive Diagnostic" description="Loading your profile and saved sessions…">
        <p role="status" className="text-sm text-slate-500">Loading…</p>
      </SectionShell>
    );
  }

  const reviewed = Boolean(profile?.reviewed_at);
  const result = session?.result ?? null;

  return (
    <SectionShell
      title="Adaptive Diagnostic"
      description="A 5-10 question adaptive diagnostic. Answer-dependent question selection, transparent evidence-based feedback — never an aptitude, hiring-probability, or job-guarantee claim."
    >
      {loadError && (
        <Card>
          <p role="alert" className="text-sm text-red-600">{loadError}</p>
        </Card>
      )}

      {!reviewed ? (
        <Card aria-label="Profile review required">
          <h2 className="text-base font-semibold text-ink">Review your profile first</h2>
          <p className="mt-2 text-sm text-slate-500">
            Both diagnostic modes require a reviewed profile, so feedback can be based on your recorded evidence.
          </p>
          <Link
            href="/onboarding"
            className="mt-4 inline-flex min-h-11 items-center justify-center rounded-lg bg-teal-600 px-4 py-2.5 text-sm font-semibold text-white transition-colors duration-150 hover:bg-teal-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600 focus-visible:ring-offset-2 focus-visible:ring-offset-paper"
          >
            Go to profile setup
          </Link>
        </Card>
      ) : (
        <>
          {!session && (
            <Card aria-label="Start a diagnostic">
              <div className="flex items-center gap-2">
                <ClipboardList size={18} aria-hidden className="text-teal-700" />
                <h2 className="text-base font-semibold text-ink">Start a diagnostic</h2>
                <StatusChip tone="warning">Deterministic local mock</StatusChip>
              </div>
              <form onSubmit={onStart} className="mt-4 flex flex-col gap-4">
                <fieldset className="flex flex-col gap-2">
                  <legend className="mb-1 block text-sm font-medium text-ink">What do you need?</legend>
                  {MODE_OPTIONS.map((option) => (
                    <label
                      key={option.value}
                      className={`flex cursor-pointer items-start gap-3 rounded-lg border p-3 text-sm transition-colors duration-150 ${
                        mode === option.value ? "border-teal-600 bg-teal-50" : "border-slate-200 bg-card hover:border-slate-300"
                      }`}
                    >
                      <input
                        type="radio"
                        name="diagnostic-mode"
                        value={option.value}
                        checked={mode === option.value}
                        onChange={() => setMode(option.value)}
                        className="mt-1"
                      />
                      <span>
                        <span className="block font-semibold text-ink">{option.title}</span>
                        <span className="mt-0.5 block text-xs text-slate-500">{option.hint}</span>
                      </span>
                    </label>
                  ))}
                </fieldset>
                {mode === "goal_diagnostic" && (
                  roles.length === 0 ? (
                    <p className="text-sm text-slate-500">
                      Add at least one target role in the{" "}
                      <Link href="/targets" className="font-semibold text-teal-700 underline">Target Workspace</Link> first.
                    </p>
                  ) : (
                    <Field label="Target role" hint="Uses one of your saved target roles.">
                      <select aria-label="Target role" className={CONTROL_CLASSES} value={role} onChange={(e) => setRole(e.target.value)}>
                        {roles.map((r) => (
                          <option key={r} value={r}>{r}</option>
                        ))}
                      </select>
                    </Field>
                  )
                )}
                <div className="flex items-center gap-3">
                  <Button type="submit" disabled={busy || !mode || (mode === "goal_diagnostic" && roles.length === 0)}>
                    {busy ? "Starting…" : "Start diagnostic"}
                  </Button>
                </div>
                {error && <p role="alert" className="text-sm text-red-600">{error}</p>}
              </form>
            </Card>
          )}

          {session && session.status === "in_progress" && (
            <Card aria-label="Diagnostic questions">
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-base font-semibold text-ink">
                  {session.mode === "career_discovery" ? "Career discovery" : `Goal diagnostic: ${session.target_role ?? ""}`}
                </h2>
                <StatusChip tone="warning">Local mock</StatusChip>
                <span className="text-xs text-slate-500">
                  Answered {session.answered_count} of {session.questions.length} selected questions (5-10 total)
                </span>
              </div>
              {session.next_question ? (
                <form onSubmit={onSubmitAnswer} className="mt-4 flex flex-col gap-4">
                  <Field
                    label={`Question ${session.next_question.ord} — ${session.next_question.dimension.replaceAll("_", " ")}`}
                    error={answerError}
                    hint={session.next_question.answer_mode === "code" ? "Code answer mode: paste or type code; it stays only in this session." : undefined}
                  >
                    <div>
                      <p className="mb-1 text-sm text-slate-600">{session.next_question.prompt}</p>
                      <textarea
                        aria-label={`Answer for question ${session.next_question.ord}`}
                        className={`${CONTROL_CLASSES}${session.next_question.answer_mode === "code" ? " font-mono" : ""}`}
                        rows={session.next_question.answer_mode === "code" ? 6 : 3}
                        value={answer}
                        onChange={(e) => {
                          setAnswer(e.target.value);
                          setAnswerError(null);
                        }}
                      />
                    </div>
                  </Field>
                  <div className="flex items-center gap-3">
                    <Button type="submit" disabled={busy}>{busy ? "Saving…" : "Save answer & continue"}</Button>
                  </div>
                  {error && <p role="alert" className="text-sm text-red-600">{error}</p>}
                </form>
              ) : (
                <div className="mt-4 flex flex-col gap-4">
                  <p className="text-sm text-slate-600">
                    All selected questions are answered ({session.answered_count}). Complete the diagnostic to see your
                    evidence-based feedback.
                  </p>
                  <Field
                    label="Integrity affirmation"
                    hint="This records that the answers are your own work. It is not an AI-authorship detection check."
                  >
                    <label className="flex cursor-pointer items-start gap-3 rounded-lg border border-slate-200 bg-card p-3 text-sm">
                      <input
                        type="checkbox"
                        className="mt-1"
                        checked={integrity}
                        onChange={(e) => setIntegrity(e.target.checked)}
                      />
                      <span>I confirm these answers are my own work and I understand the feedback is based only on my recorded answers and profile.</span>
                    </label>
                  </Field>
                  <div className="flex items-center gap-3">
                    <Button onClick={onComplete} disabled={busy || !integrity || !session.can_complete}>
                      {busy ? "Completing…" : "Complete diagnostic"}
                    </Button>
                    {!session.can_complete && <span className="text-xs text-slate-500">Answer at least 5 questions first.</span>}
                  </div>
                  {error && <p role="alert" className="text-sm text-red-600">{error}</p>}
                </div>
              )}
            </Card>
          )}

          {session && session.status === "completed" && result && (
            <Card aria-label="Diagnostic feedback">
              <div className="flex flex-wrap items-center gap-2">
                <ShieldCheck size={18} aria-hidden className="text-teal-700" />
                <h2 className="text-base font-semibold text-ink">Dimension feedback</h2>
                <StatusChip tone="warning">Local mock · evidence only</StatusChip>
              </div>
              <p className="mt-2 text-sm text-slate-500">{result.disclaimer}</p>
              <ul className="mt-3 flex flex-col gap-3" aria-label="Dimension feedback">
                {result.dimensions.map((dimension) => (
                  <li key={dimension.key} className="rounded-lg border border-slate-200 bg-paper px-3 py-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-sm font-semibold text-ink">{dimension.label}</span>
                      <StatusChip tone={dimension.level === "evidenced" ? "positive" : dimension.level === "partially_evidenced" ? "warning" : "neutral"}>
                        {DIMENSION_LEVEL_LABELS[dimension.level]}
                      </StatusChip>
                    </div>
                    <p className="mt-1 text-xs text-slate-500">Rule: {dimension.rule}</p>
                    {dimension.evidence.length > 0 && (
                      <ul className="mt-1 list-disc pl-5 text-xs text-slate-600">
                        {dimension.evidence.map((item, index) => (
                          <li key={index}>{item}</li>
                        ))}
                      </ul>
                    )}
                  </li>
                ))}
              </ul>
              <p className="mt-3 text-xs text-slate-500">
                Market data: {result.market.available
                  ? `supplied by you — source ${result.market.source}, as of ${result.market.as_of}. ${result.market.note}`
                  : result.market.note}
              </p>
            </Card>
          )}

          {session && session.status === "completed" && result?.career_paths && (
            <Card aria-label="Suggested career paths">
              <h2 className="text-base font-semibold text-ink">Ranked career paths (decision aid — not a verdict)</h2>
              <p className="mt-1 text-sm text-slate-500">
                Ranked from your reviewed profile and recorded answers only. Nothing becomes your active goal until you
                review and explicitly confirm it.
              </p>
              <ol className="mt-3 flex flex-col gap-3">
                {result.career_paths.map((path) => (
                  <li key={path.id} className="rounded-lg border border-slate-200 bg-paper px-3 py-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-sm font-semibold text-ink">
                        {path.rank}. {path.family}
                      </span>
                      {session.confirmed_goal === path.family && <StatusChip tone="positive">Active goal</StatusChip>}
                    </div>
                    <ul className="mt-1 list-disc pl-5 text-xs text-slate-600" aria-label={`Evidence for ${path.family}`}>
                      {path.why.map((item, index) => (
                        <li key={index}>{item}</li>
                      ))}
                    </ul>
                    {path.evidence_gaps.length > 0 && (
                      <ul className="mt-1 list-disc pl-5 text-xs text-slate-500" aria-label={`Evidence gaps for ${path.family}`}>
                        {path.evidence_gaps.map((item, index) => (
                          <li key={index}>{item}</li>
                        ))}
                      </ul>
                    )}
                    {!session.confirmed_goal && (
                      <div className="mt-2">
                        <ConfirmButton
                          label={`Set "${path.family}" as my active goal`}
                          confirmLabel={`Confirm: set "${path.family}" as my active goal`}
                          onConfirm={() => void onConfirmGoal(path.family)}
                        />
                        {confirmingPath === path.family && <span className="ml-2 text-xs text-slate-500">Confirming…</span>}
                      </div>
                    )}
                  </li>
                ))}
              </ol>
              {notice && <p role="status" className="mt-3 text-sm text-emerald-700">{notice}</p>}
              {error && <p role="alert" className="mt-3 text-sm text-red-600">{error}</p>}
            </Card>
          )}
        </>
      )}

      <Card aria-label="Diagnostic sessions">
        <div className="flex items-center gap-2">
          <History size={18} aria-hidden className="text-teal-700" />
          <h2 className="text-base font-semibold text-ink">Diagnostic sessions</h2>
        </div>
        {sessions.length === 0 ? (
          <p className="mt-2 text-sm text-slate-500">No diagnostic sessions yet.</p>
        ) : (
          <ul className="mt-3 flex flex-col gap-2">
            {sessions.map((item) => (
              <li key={item.id} className="flex flex-wrap items-center gap-2 rounded-lg border border-slate-200 bg-paper px-3 py-2 text-sm">
                <span className="font-semibold text-ink">
                  {item.mode === "career_discovery" ? "Career discovery" : `Goal: ${item.target_role ?? ""}`}
                </span>
                <StatusChip tone={item.status === "completed" ? "positive" : "neutral"}>{item.status === "completed" ? "completed" : "in progress"}</StatusChip>
                {item.confirmed_goal && <StatusChip tone="positive">goal: {item.confirmed_goal}</StatusChip>}
                <span className="text-xs text-slate-500">{item.started_at}</span>
                <span className="ml-auto">
                  <ConfirmButton label="Delete session" confirmLabel="Click again to delete" onConfirm={() => void onDeleteSession(item.id)} />
                </span>
              </li>
            ))}
          </ul>
        )}
      </Card>

      <Card aria-label="Prior attempts">
        <div className="flex items-center gap-2">
          <History size={18} aria-hidden className="text-teal-700" />
          <h2 className="text-base font-semibold text-ink">Prior goal-diagnostic attempts</h2>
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
