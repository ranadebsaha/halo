"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";

import { useEffect, useRef, useState } from "react";

import { ArrowLeft, ArrowRight, Send } from "lucide-react";

import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import DetailsStep from "@/components/setup/DetailsStep";
import ExperienceStep from "@/components/setup/ExperienceStep";
import GoalStep from "@/components/setup/GoalStep";
import ResumeStep from "@/components/setup/ResumeStep";
import ReviewStep from "@/components/setup/ReviewStep";
import SkillsStep from "@/components/setup/SkillsStep";
import {
  advanceOnboardingState,
  backOnboardingState,
  getAuthMe,
  getOnboardingState,
  getProfileDraft,
  getResumeExtraction,
  getReviewedProfile,
  saveProfileDraft,
  submitProfile,
  type ResumeMetadataRecord,
} from "@/lib/api";
import { ONBOARDING_STEPS, SETUP_STEP_LABELS, stepIndex, type OnboardingStep } from "@/lib/onboarding";
import {
  applyExtraction,
  draftFromReviewed,
  emptyDraft,
  emptyMarks,
  type FieldMarks,
  type ProfileDraft,
  type ResumeExtraction,
} from "@/lib/profile";
import type { OnboardingState } from "@/lib/types";

type SaveState = "idle" | "saving" | "saved" | "error";

// Task 15: resume-first, resumable, multi-step profile setup. The step shown is
// the server-recorded one (resume after refresh); the draft autosaves through
// the authenticated API; only the final review submit persists the reviewed
// profile and completes the server-owned onboarding version.
export default function OnboardingPage() {
  const router = useRouter();
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [state, setState] = useState<OnboardingState | null>(null);
  const [draft, setDraft] = useState<ProfileDraft>(emptyDraft());
  const [resume, setResume] = useState<ResumeMetadataRecord | null>(null);
  const [extraction, setExtraction] = useState<ResumeExtraction | null>(null);
  const [marks, setMarks] = useState<FieldMarks>(emptyMarks());
  const [accountName, setAccountName] = useState("");
  const [saveState, setSaveState] = useState<SaveState>("idle");
  const [actionError, setActionError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [navBusy, setNavBusy] = useState(false);
  const draftRef = useRef(draft);
  draftRef.current = draft;

  // Keep the setup shell's step label in sync: it lives outside this page and
  // the route never changes when the step advances.
  useEffect(() => {
    if (state) window.dispatchEvent(new Event("rds:onboarding-changed"));
  }, [state]);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const [onboardingState, draftResult, reviewed, me] = await Promise.all([
          getOnboardingState(),
          getProfileDraft(),
          getReviewedProfile(),
          getAuthMe(),
        ]);
        let savedExtraction: ResumeExtraction | null = null;
        try {
          savedExtraction = await getResumeExtraction();
        } catch {
          savedExtraction = null; // 404: no current draft
        }
        if (cancelled) return;
        setState(onboardingState);
        setAccountName(me.name);
        setExtraction(savedExtraction);
        let initial = draftResult.draft ?? draftFromReviewed(reviewed) ?? emptyDraft();
        let initialMarks = emptyMarks();
        // A fresh setup with a current extraction prefills from the resume;
        // an existing draft (or reviewed profile) is never overwritten.
        if (draftResult.draft === null && savedExtraction) {
          const merged = applyExtraction(initial, savedExtraction);
          initial = merged.draft;
          initialMarks = merged.marks;
        }
        setDraft(initial);
        setMarks(initialMarks);
        setResume(reviewed.resume);
        setLoading(false);
      } catch (err) {
        if (!cancelled) {
          setLoadError(err instanceof Error ? err.message : "Could not load your setup.");
          setLoading(false);
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  function onExtracted(result: ResumeExtraction) {
    const merged = applyExtraction(draftRef.current, result);
    setDraft(merged.draft);
    setMarks(merged.marks);
    setExtraction(result);
    setResume({
      id: 0,
      file_name: result.resume.file_name,
      file_type: result.resume.file_type,
      size_bytes: result.resume.size_bytes,
      extraction_status: result.resume.extraction_status,
      created_at: result.created_at,
    });
  }

  function onResumeRemoved() {
    setExtraction(null);
    setMarks(emptyMarks());
    setResume(null);
  }

  // Autosave the draft (debounced) through the authenticated API.
  useEffect(() => {
    if (loading || !state) return;
    setSaveState("saving");
    const handle = setTimeout(() => {
      saveProfileDraft(draftRef.current)
        .then(() => setSaveState("saved"))
        .catch(() => setSaveState("error"));
    }, 800);
    return () => clearTimeout(handle);
  }, [draft, loading, state]);

  const step: OnboardingStep = state ? (ONBOARDING_STEPS.includes(state.step as OnboardingStep) ? (state.step as OnboardingStep) : ONBOARDING_STEPS[0]) : ONBOARDING_STEPS[0];
  const index = stepIndex(step);
  const isLast = index === ONBOARDING_STEPS.length - 1;

  async function goBack() {
    if (index === 0 || navBusy) return;
    setNavBusy(true);
    setActionError(null);
    const target = ONBOARDING_STEPS[index - 1];
    try {
      const next = await backOnboardingState({ step: target });
      setState(next);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Could not go back.");
    } finally {
      setNavBusy(false);
    }
  }

  async function goForward() {
    if (navBusy) return;
    setNavBusy(true);
    setActionError(null);
    try {
      const next = await advanceOnboardingState({ step });
      setState(next);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Could not continue.");
    } finally {
      setNavBusy(false);
    }
  }

  function gotoStep(target: number) {
    const targetStep = ONBOARDING_STEPS[target];
    if (target < index) {
      // Edit from the review screen: record the back transition server-side too.
      backOnboardingState({ step: targetStep })
        .then((next) => setState(next))
        .catch(() => setState({ ...(state as OnboardingState), step: targetStep }));
    } else {
      setState({ ...(state as OnboardingState), step: targetStep });
    }
  }

  async function onSubmit() {
    if (submitting) return;
    setSubmitting(true);
    setActionError(null);
    try {
      await submitProfile(draftRef.current);
      router.replace("/dashboard");
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Could not save your profile. Please retry.");
      setSubmitting(false);
    }
  }

  if (loading) {
    return (
      <p role="status" className="py-10 text-sm text-slate-500">
        Loading your setup…
      </p>
    );
  }

  if (loadError) {
    return (
      <Card>
        <p role="alert" className="text-sm text-red-600">{loadError}</p>
      </Card>
    );
  }

  return (
    <div className="flex flex-col gap-6">
      {step === "resume" && (
        <ResumeStep
          resume={resume}
          extraction={extraction}
          accountName={accountName}
          onExtracted={onExtracted}
          onRemoved={onResumeRemoved}
        />
      )}
      {step === "details" && <DetailsStep draft={draft} onChange={setDraft} />}
      {step === "experience" && <ExperienceStep draft={draft} onChange={setDraft} />}
      {step === "skills" && <SkillsStep draft={draft} onChange={setDraft} />}
      {step === "goal" && <GoalStep draft={draft} onChange={setDraft} />}
      {step === "review" && <ReviewStep draft={draft} resume={resume} extraction={extraction} marks={marks} onEdit={gotoStep} />}

      {actionError && (
        <Card>
          <p role="alert" className="text-sm text-red-600">{actionError}</p>
        </Card>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <Button variant="secondary" onClick={goBack} disabled={index === 0 || navBusy}>
            <ArrowLeft size={16} aria-hidden />
            Back
          </Button>
          {state?.status === "completed" && (
            <Link
              href="/profile"
              className="inline-flex min-h-11 items-center rounded-lg border border-slate-300 bg-card px-4 py-2.5 text-sm font-semibold text-ink transition-colors duration-150 hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600"
            >
              Cancel edit
            </Link>
          )}
        </div>
        <div className="flex items-center gap-3">
          <span role="status" aria-live="polite" className="text-xs text-slate-500">
            {saveState === "saving" && "Saving draft…"}
            {saveState === "saved" && "Draft saved"}
            {saveState === "error" && (
              <span role="alert" className="text-red-600">
                Draft not saved —{" "}
                <button type="button" className="underline" onClick={() => setDraft({ ...draftRef.current })}>
                  retry
                </button>
              </span>
            )}
          </span>
          {isLast ? (
            <Button onClick={onSubmit} disabled={submitting || navBusy}>
              <Send size={16} aria-hidden />
              {submitting ? "Submitting…" : "Confirm and save profile"}
            </Button>
          ) : (
            <Button onClick={goForward} disabled={navBusy}>
              Continue
              <ArrowRight size={16} aria-hidden />
            </Button>
          )}
        </div>
      </div>
      <p className="text-xs text-slate-500">
        Step {index + 1} of {ONBOARDING_STEPS.length}: {SETUP_STEP_LABELS[step]}
      </p>
    </div>
  );
}
