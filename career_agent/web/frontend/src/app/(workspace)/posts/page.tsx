"use client";

import Link from "next/link";

import { useEffect, useState } from "react";

import { Share2, Trash2 } from "lucide-react";

import SectionShell from "@/components/SectionShell";

import SourceContextPanel from "@/components/SourceContextPanel";

import Button from "@/components/ui/Button";

import Card from "@/components/ui/Card";

import Field, { CONTROL_CLASSES } from "@/components/ui/Field";

import StatusChip from "@/components/ui/StatusChip";

import {
  deleteSocialDraft,
  draftPosts,
  listApplications,
  listMailTriageRecords,
  listSocialDrafts,
  saveSocialDraft,
} from "@/lib/api";

import type { SocialDraftRecord } from "@/lib/api";

import type { PostsDraftResponse } from "@/lib/types";

const PLATFORMS = ["linkedin", "x"] as const;

export default function PostsPage() {
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [hasSelection, setHasSelection] = useState(false);
  const [drafts, setDrafts] = useState<SocialDraftRecord[]>([]);

  const [details, setDetails] = useState("");
  const [sourceContext, setSourceContext] = useState("");
  const [result, setResult] = useState<PostsDraftResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState(false);
  const [confirmId, setConfirmId] = useState<number | null>(null);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        // Drafts are only offered after a recorded selection/offer/win — either a
        // Selected/Offer/Winner triage record or a selected application.
        const [triage, applications, savedDrafts] = await Promise.all([
          listMailTriageRecords(),
          listApplications(),
          listSocialDrafts(),
        ]);
        if (cancelled) return;
        setHasSelection(
          triage.some((r) => r.status === "Selected/Offer/Winner") || applications.some((a) => a.status === "selected")
        );
        setDrafts(savedDrafts);
      } catch (err) {
        if (!cancelled) setLoadError(err instanceof Error ? err.message : "Could not load your drafts.");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    load();
    return () => {
      cancelled = true;
    };
  }, []);

  async function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const response = await draftPosts({
        status: "Selected/Offer/Winner",
        details,
        source_context: sourceContext,
      });
      setResult(response);
      // Persist both drafts as user-scoped records (the server enforces the
      // selection gate again on save).
      await Promise.all([
        saveSocialDraft({ platform: "linkedin", content: response.linkedin }),
        saveSocialDraft({ platform: "x", content: response.x }),
      ]);
      setDrafts(await listSocialDrafts());
      setSaved(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Request failed");
    } finally {
      setBusy(false);
    }
  }

  async function onRemove(id: number) {
    setError(null);
    try {
      await deleteSocialDraft(id);
      setDrafts(await listSocialDrafts());
      setConfirmId(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not remove the draft.");
      setConfirmId(null);
    }
  }

  if (loading) {
    return (
      <SectionShell title="Social Drafts" description="Loading your saved drafts…">
        <p role="status" className="text-sm text-slate-500">Loading…</p>
      </SectionShell>
    );
  }

  return (
    <SectionShell
      title="Social Drafts"
      description="On a recorded selection, offer, or win, draft clearly distinct LinkedIn and X posts without inventing facts."
    >
      <div className="flex min-w-0 flex-col gap-6">
        {loadError && (
          <Card>
            <p role="alert" className="text-sm text-red-600">{loadError}</p>
          </Card>
        )}

        {!hasSelection ? (
          <Card aria-label="Drafts locked until a recorded selection">
            <div className="flex items-center gap-2">
              <Share2 size={18} aria-hidden className="text-teal-700" />
              <h2 className="text-base font-semibold text-ink">Drafts unlock after a recorded selection</h2>
            </div>
            <p className="mt-2 text-sm text-slate-500">
              Social drafts are offered only after you record a genuine selection, offer, or win — in Email Triage or
              the Activity Tracker. Nothing is drafted before that.
            </p>
            <div className="mt-4 flex flex-wrap gap-3">
              <Link
                href="/mail"
                className="inline-flex min-h-11 items-center justify-center rounded-lg bg-teal-600 px-4 py-2.5 text-sm font-semibold text-white transition-colors duration-150 hover:bg-teal-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600 focus-visible:ring-offset-2 focus-visible:ring-offset-paper"
              >
                Go to Email Triage
              </Link>
              <Link
                href="/activity"
                className="inline-flex min-h-11 items-center justify-center rounded-lg border border-slate-300 bg-card px-4 py-2.5 text-sm font-semibold text-ink transition-colors duration-150 hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600 focus-visible:ring-offset-2 focus-visible:ring-offset-paper"
              >
                Go to Activity Tracker
              </Link>
            </div>
          </Card>
        ) : (
          <Card>
            <form onSubmit={onSubmit} className="flex flex-col gap-4">
              <Field label="Selection / offer / win details">
                <textarea
                  aria-label="Selection / offer / win details"
                  className={CONTROL_CLASSES}
                  rows={5}
                  placeholder="Describe the outcome using only supplied facts."
                  value={details}
                  onChange={(event) => setDetails(event.target.value)}
                />
              </Field>
              <SourceContextPanel value={sourceContext} onChange={setSourceContext} />
              <div className="flex items-center gap-3">
                <Button type="submit" disabled={busy || !details.trim() || !sourceContext.trim()}>
                  {busy ? "Drafting…" : "Draft posts"}
                </Button>
                {saved && <StatusChip tone="positive">Drafts saved</StatusChip>}
              </div>
              {error && <p role="alert" className="text-sm text-red-600">{error}</p>}
            </form>
          </Card>
        )}

        {result && hasSelection && (
          <div aria-label="Post drafts" className="grid gap-4">
            {PLATFORMS.map((platform) => (
              <Card key={platform}>
                <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
                  {platform === "linkedin" ? "LinkedIn draft" : "X draft"}
                </h2>
                <p className="mt-2 whitespace-pre-wrap text-sm text-ink">{result[platform]}</p>
              </Card>
            ))}
          </div>
        )}
      </div>

      <Card aria-label="Saved drafts">
        <h2 className="text-base font-semibold text-ink">Saved drafts</h2>
        {drafts.length === 0 ? (
          <p className="mt-2 text-sm text-slate-500">No drafts saved yet.</p>
        ) : (
          <ul className="mt-3 flex flex-col gap-3" aria-label="Saved drafts list">
            {drafts.map((draft) => (
              <li key={draft.id} className="rounded-lg border border-slate-200 bg-paper p-3">
                <div className="flex min-h-11 flex-wrap items-center justify-between gap-2">
                  <StatusChip tone={draft.platform === "linkedin" ? "positive" : "neutral"}>
                    {draft.platform === "linkedin" ? "LinkedIn" : "X"}
                  </StatusChip>
                  {confirmId === draft.id ? (
                    <span className="flex items-center gap-2">
                      <button
                        type="button"
                        aria-label={`Confirm remove ${draft.platform} draft`}
                        className="min-h-11 rounded-lg bg-red-600 px-3 text-sm font-semibold text-white transition-colors duration-150 hover:bg-red-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-600"
                        onClick={() => void onRemove(draft.id)}
                      >
                        Confirm remove
                      </button>
                      <button
                        type="button"
                        aria-label={`Keep ${draft.platform} draft`}
                        className="min-h-11 rounded-lg border border-slate-300 bg-card px-3 text-sm font-semibold text-ink transition-colors duration-150 hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600"
                        onClick={() => setConfirmId(null)}
                      >
                        Keep
                      </button>
                    </span>
                  ) : (
                    <button
                      type="button"
                      aria-label={`Remove ${draft.platform} draft`}
                      className="flex min-h-11 min-w-11 items-center justify-center rounded-lg text-red-700 transition-colors duration-150 hover:bg-red-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-600"
                      onClick={() => setConfirmId(draft.id)}
                    >
                      <Trash2 size={16} aria-hidden />
                    </button>
                  )}
                </div>
                <p className="mt-2 whitespace-pre-wrap text-sm text-ink">{draft.content}</p>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </SectionShell>
  );
}
