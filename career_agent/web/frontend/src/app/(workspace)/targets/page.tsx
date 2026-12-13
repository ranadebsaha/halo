"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { Briefcase, Building2, Sparkles, Target, Trash2 } from "lucide-react";

import SectionShell from "@/components/SectionShell";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import Field, { CONTROL_CLASSES } from "@/components/ui/Field";
import StatusChip from "@/components/ui/StatusChip";
import { addTarget, deleteTarget, getProfile, listTargets, saveProfile } from "@/lib/api";
import type { TargetRecord } from "@/lib/api";

type TargetKind = "role" | "company";

const WORK_MODES = ["", "Remote", "Hybrid", "On-site", "Any"];

function TargetList({
  kind,
  label,
  singular,
  icon,
  targets,
  busy,
  onAdd,
  onRemove,
}: {
  kind: TargetKind;
  label: string;
  singular: string;
  icon: React.ReactNode;
  targets: TargetRecord[];
  busy: boolean;
  onAdd: (kind: TargetKind, value: string) => Promise<void>;
  onRemove: (id: number) => Promise<void>;
}) {
  const [value, setValue] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [confirmId, setConfirmId] = useState<number | null>(null);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    const trimmed = value.trim();
    if (!trimmed) {
      setError(`${label} cannot be empty.`);
      return;
    }
    setError(null);
    try {
      await onAdd(kind, trimmed);
      setValue("");
    } catch (err) {
      setError(err instanceof Error ? err.message : `Could not add ${label.toLowerCase()}.`);
    }
  }

  return (
    <Card aria-label={`${label} list`}>
      <div className="flex items-center gap-2">
        {icon}
        <h2 className="text-base font-semibold text-ink">{label}</h2>
      </div>
      {targets.length === 0 ? (
        <p className="mt-2 text-sm text-slate-500">No {label.toLowerCase()} yet. Add your first one below.</p>
      ) : (
        <ul className="mt-3 flex flex-col gap-2" aria-label={`${label} items`}>
          {targets.map((target) => (
            <li
              key={target.id}
              className="flex min-h-11 items-center justify-between gap-2 rounded-lg border border-slate-200 bg-paper px-3 py-2"
            >
              <span className="text-sm text-ink">{target.value}</span>
              {confirmId === target.id ? (
                <span className="flex items-center gap-2">
                  <button
                    type="button"
                    aria-label={`Confirm remove ${target.value}`}
                    className="min-h-11 rounded-lg bg-red-600 px-3 text-sm font-semibold text-white transition-colors duration-150 hover:bg-red-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-600"
                    onClick={async () => {
                      setConfirmId(null);
                      try {
                        await onRemove(target.id);
                      } catch (err) {
                        setError(err instanceof Error ? err.message : `Could not remove ${target.value}.`);
                      }
                    }}
                  >
                    Confirm remove
                  </button>
                  <button
                    type="button"
                    aria-label={`Keep ${target.value}`}
                    className="min-h-11 rounded-lg border border-slate-300 bg-card px-3 text-sm font-semibold text-ink transition-colors duration-150 hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600"
                    onClick={() => setConfirmId(null)}
                  >
                    Keep
                  </button>
                </span>
              ) : (
                <button
                  type="button"
                  aria-label={`Remove ${target.value}`}
                  disabled={busy}
                  className="flex min-h-11 min-w-11 items-center justify-center rounded-lg text-red-700 transition-colors duration-150 hover:bg-red-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-600 disabled:opacity-50"
                  onClick={() => setConfirmId(target.id)}
                >
                  <Trash2 size={16} aria-hidden />
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
      <form onSubmit={submit} className="mt-4 flex flex-col gap-2 sm:flex-row">
        <Field label={`Add ${singular}`} error={error}>
          <input
            aria-label={`New ${singular}`}
            className={CONTROL_CLASSES}
            value={value}
            placeholder={`e.g. ${kind === "role" ? "Frontend Engineer" : "Acme"}`}
            onChange={(e) => setValue(e.target.value)}
          />
        </Field>
        <div className="sm:pt-7">
          <Button type="submit" aria-label={`Add ${singular}`} disabled={busy || !value.trim()}>
            Add
          </Button>
        </div>
      </form>
    </Card>
  );
}

export default function TargetWorkspacePage() {
  const [loading, setLoading] = useState(true);
  const [targets, setTargets] = useState<TargetRecord[]>([]);
  const [listBusy, setListBusy] = useState(false);
  const [listError, setListError] = useState<string | null>(null);

  const [headline, setHeadline] = useState<string | null>(null);
  const [goal, setGoal] = useState("");
  const [workMode, setWorkMode] = useState("");
  const [location, setLocation] = useState("");
  const [focus, setFocus] = useState("");
  const [profileBusy, setProfileBusy] = useState(false);
  const [profileSaved, setProfileSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // Two equal ways to set the goal (Task 17's contract): name it yourself, or
  // let the career-discovery diagnostic recommend paths for you to confirm.
  const [goalPath, setGoalPath] = useState<"known" | "discover">("known");

  useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        const [profile, targetList] = await Promise.all([getProfile(), listTargets()]);
        if (cancelled) return;
        setHeadline(profile.headline ?? null);
        setGoal(profile.goal ?? "");
        setWorkMode(profile.work_mode ?? "");
        setLocation(profile.location ?? "");
        setFocus(profile.preparation_focus ?? "");
        setTargets(targetList);
      } catch (err) {
        if (!cancelled) setListError(err instanceof Error ? err.message : "Could not load your workspace.");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    load();
    return () => {
      cancelled = true;
    };
  }, []);

  async function onAdd(kind: TargetKind, value: string) {
    setListBusy(true);
    setListError(null);
    try {
      await addTarget({ kind, value });
      setTargets(await listTargets());
    } finally {
      setListBusy(false);
    }
  }

  async function onRemove(id: number) {
    setListBusy(true);
    setListError(null);
    try {
      await deleteTarget(id);
      setTargets(await listTargets());
    } finally {
      setListBusy(false);
    }
  }

  async function onSaveProfile(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    // An intention with no goal and no target role is not saved as if it were
    // one: the user either names a direction or chooses the discovery path.
    if (goalPath === "known" && !goal.trim() && roles.length === 0) {
      setError("Add a career goal or at least one target role first — or choose “Let AI decide for me” below and we will work it out from your profile.");
      return;
    }
    setProfileBusy(true);
    setProfileSaved(false);
    try {
      // PUT is a full replace: always send every field.
      await saveProfile({
        goal: goal.trim() || null,
        work_mode: workMode || null,
        location: location.trim() || null,
        preparation_focus: focus.trim() || null,
        headline,
      });
      setProfileSaved(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save your career intention.");
    } finally {
      setProfileBusy(false);
    }
  }

  const roles = targets.filter((t) => t.kind === "role");
  const companies = targets.filter((t) => t.kind === "company");
  const canSaveKnown = goalPath === "discover" || Boolean(goal.trim()) || roles.length > 0;

  if (loading) {
    return (
      <SectionShell title="Target Workspace" description="Loading your targets…">
        <p role="status" className="text-sm text-slate-500">Loading your workspace…</p>
      </SectionShell>
    );
  }

  return (
    <SectionShell
      title="Target Workspace"
      description="Your editable career intention and target roles/companies. Everything is stored only for your own account on the local server."
    >
      <Card aria-label="Choose how to set your goal" className="lg:col-span-2">
        <h2 className="text-base font-semibold text-ink">How do you want to set your goal?</h2>
        <div className="mt-3 grid gap-3 sm:grid-cols-2" role="radiogroup" aria-label="Goal setting path">
          <button
            type="button"
            role="radio"
            aria-checked={goalPath === "known"}
            onClick={() => setGoalPath("known")}
            className={`min-h-11 rounded-lg border p-3 text-left transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600 ${
              goalPath === "known" ? "border-teal-600 bg-teal-50" : "border-slate-300 bg-card hover:bg-slate-50"
            }`}
          >
            <span className="flex items-center gap-2 text-sm font-semibold text-ink">
              <Target size={16} aria-hidden className="text-teal-700" /> I know my goal
            </span>
            <span className="mt-1 block text-xs text-slate-500">
              Name a career goal or target roles yourself, then take a goal-specific diagnostic.
            </span>
          </button>
          <button
            type="button"
            role="radio"
            aria-checked={goalPath === "discover"}
            onClick={() => setGoalPath("discover")}
            className={`min-h-11 rounded-lg border p-3 text-left transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600 ${
              goalPath === "discover" ? "border-teal-600 bg-teal-50" : "border-slate-300 bg-card hover:bg-slate-50"
            }`}
          >
            <span className="flex items-center gap-2 text-sm font-semibold text-ink">
              <Sparkles size={16} aria-hidden className="text-teal-700" /> Let AI decide for me
            </span>
            <span className="mt-1 block text-xs text-slate-500">
              No goal needed. Answer a short discovery diagnostic built from your profile, review the
              suggested career paths, and confirm the one you want — nothing is saved as your goal until you confirm it.
            </span>
          </button>
        </div>
        {goalPath === "discover" && (
          <div className="mt-3 flex flex-wrap items-center gap-3">
            <Link
              href="/resume?mode=career_discovery&autostart=1"
              className="inline-flex min-h-11 items-center gap-2 rounded-lg bg-teal-600 px-4 py-2.5 text-sm font-semibold text-white transition-colors duration-150 hover:bg-teal-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600 focus-visible:ring-offset-2"
            >
              <Sparkles size={16} aria-hidden />
              Start career discovery
            </Link>
            <span className="text-xs text-slate-500">You can still save work mode, location and focus below first.</span>
          </div>
        )}
      </Card>

      <Card aria-label="Career intention">
        <div className="flex items-center gap-2">
          <Target size={18} aria-hidden className="text-teal-700" />
          <h2 className="text-base font-semibold text-ink">Career intention</h2>
        </div>
        <form onSubmit={onSaveProfile} className="mt-4 flex flex-col gap-4">
          <Field label="Career goal" hint="The concrete role or direction you are aiming for.">
            <input
              aria-label="Career goal"
              className={CONTROL_CLASSES}
              value={goal}
              placeholder="e.g. Backend engineer at a startup"
              onChange={(e) => setGoal(e.target.value)}
            />
          </Field>
          <Field label="Preferred work mode">
            <select
              aria-label="Preferred work mode"
              className={CONTROL_CLASSES}
              value={workMode}
              onChange={(e) => setWorkMode(e.target.value)}
            >
              {WORK_MODES.map((mode) => (
                <option key={mode || "any"} value={mode}>
                  {mode || "Not specified"}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Location">
            <input
              aria-label="Location"
              className={CONTROL_CLASSES}
              value={location}
              placeholder="City or region"
              onChange={(e) => setLocation(e.target.value)}
            />
          </Field>
          <Field label="Preparation focus" hint="What you are preparing right now.">
            <input
              aria-label="Preparation focus"
              className={CONTROL_CLASSES}
              value={focus}
              placeholder="e.g. DSA, system design, portfolio"
              onChange={(e) => setFocus(e.target.value)}
            />
          </Field>
          <div className="flex flex-wrap items-center gap-3">
            <Button type="submit" disabled={profileBusy || !canSaveKnown}>
              {profileBusy ? "Saving…" : "Save intention"}
            </Button>
            {profileSaved && <StatusChip tone="positive">Saved</StatusChip>}
            {!canSaveKnown && (
              <span className="text-xs text-slate-500">
                Add a career goal or a target role to save — or choose “Let AI decide for me” above.
              </span>
            )}
          </div>
          {error && (
            <p role="alert" className="text-sm text-red-600">{error}</p>
          )}
        </form>
      </Card>

      <div className="flex flex-col gap-6">
        {listError && (
          <p role="alert" className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
            {listError}
          </p>
        )}
        <TargetList
          kind="role"
          label="Target roles"
          singular="target role"
          icon={<Briefcase size={18} aria-hidden className="text-teal-700" />}
          targets={roles}
          busy={listBusy}
          onAdd={onAdd}
          onRemove={onRemove}
        />
        <TargetList
          kind="company"
          label="Target companies"
          singular="target company"
          icon={<Building2 size={18} aria-hidden className="text-teal-700" />}
          targets={companies}
          busy={listBusy}
          onAdd={onAdd}
          onRemove={onRemove}
        />
      </div>

    </SectionShell>
  );
}
