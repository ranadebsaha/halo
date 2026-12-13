"use client";

import { useEffect, useRef, useState } from "react";

import { Compass, Send, X } from "lucide-react";

import Button from "@/components/ui/Button";

import { ASSISTANT_MEMORY_NOTE, contextSourceLabel, type AssistantContext } from "@/lib/assistant";
import { assistantChat, getAssistantContext } from "@/lib/api";
import type { ChatMessage } from "@/lib/types";

// Task 21: a collapsible assistant rail on wide screens and a drawer on small
// ones. The browser contributes the conversation only — the trusted context is
// assembled server-side and disclosed here, and nothing is persisted.
export default function AssistantRail() {
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [context, setContext] = useState<AssistantContext | null>(null);
  const [contextError, setContextError] = useState<string | null>(null);
  const [contextUsed, setContextUsed] = useState<string[] | null>(null);
  const [topOffset, setTopOffset] = useState(64);
  const toggleRef = useRef<HTMLButtonElement>(null);
  const refocusToggleRef = useRef(false);

  // Return focus to the toggle after the panel closes (the toggle is hidden
  // while open, so it can only be focused once it renders visible again).
  useEffect(() => {
    if (!open && refocusToggleRef.current) {
      refocusToggleRef.current = false;
      toggleRef.current?.focus();
    }
  }, [open]);

  // The panel starts exactly where the sticky top nav bar ends. The header
  // height differs between mobile and desktop, so measure it instead of
  // guessing a pixel value.
  useEffect(() => {
    function measure() {
      const header = document.querySelector("header");
      if (header) setTopOffset(Math.round(header.getBoundingClientRect().height));
    }
    measure();
    window.addEventListener("resize", measure);
    return () => window.removeEventListener("resize", measure);
  }, []);

  function closeAndRefocus() {
    refocusToggleRef.current = true;
    setOpen(false);
  }

  useEffect(() => {
    if (!open) return;
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") closeAndRefocus();
    }
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  useEffect(() => {
    if (!open || context !== null) return;
    let cancelled = false;
    getAssistantContext()
      .then((next) => {
        if (!cancelled) setContext(next);
      })
      .catch((err) => {
        if (!cancelled) setContextError(err instanceof Error ? err.message : "Could not read your context.");
      });
    return () => {
      cancelled = true;
    };
  }, [open, context]);

  async function onSend(event: React.FormEvent) {
    event.preventDefault();
    const content = draft.trim();
    if (!content) return;
    setError(null);
    const next: ChatMessage[] = [...messages, { role: "user", content }];
    setMessages(next);
    setDraft("");
    setBusy(true);
    try {
      const response = await assistantChat({ messages: next });
      setMessages([...next, { role: "assistant", content: response.reply }]);
      setContextUsed(response.context.sources);
    } catch (err) {
      setError(err instanceof Error ? err.message : "The assistant could not answer just now.");
    } finally {
      setBusy(false);
    }
  }

  const shownSources = contextUsed ?? context?.sources ?? [];

  return (
    <>
      <button
        ref={toggleRef}
        type="button"
        aria-expanded={open}
        aria-controls="career-assistant"
        onClick={() => setOpen((current) => !current)}
        className={`fixed bottom-4 right-4 z-[60] inline-flex min-h-11 items-center gap-2 rounded-full bg-ink px-4 py-2 text-sm font-semibold text-white shadow-card transition-colors duration-150 hover:bg-slate-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600 focus-visible:ring-offset-2 lg:bottom-auto lg:top-4 ${
          // One close control only: while the panel is open the black toggle
          // pill disappears and the panel's own large close button is used.
          open ? "hidden" : ""
        }`}
      >
        <Compass size={16} aria-hidden />
        Assistant
      </button>

      {open && (
        <div
          aria-hidden
          onClick={() => setOpen(false)}
          className="fixed inset-x-0 bottom-0 z-40 bg-ink/30"
          style={{ top: topOffset }}
        />
      )}

      <aside
        id="career-assistant"
        aria-label="Career assistant"
        hidden={!open}
        style={{ top: topOffset }}
        className={`fixed bottom-0 right-0 z-50 flex w-full max-w-sm flex-col gap-3 overflow-y-auto border-l border-t border-slate-200 bg-card p-4 shadow-card lg:w-96 ${
          open ? "" : "hidden"
        }`}
      >
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0 pt-1.5">
            <h2 className="text-base font-semibold text-ink">Career assistant</h2>
            <p className="mt-1 text-xs text-slate-500">{ASSISTANT_MEMORY_NOTE}</p>
          </div>
          <button
            type="button"
            aria-label="Close"
            onClick={closeAndRefocus}
            className="flex min-h-12 min-w-12 shrink-0 items-center justify-center rounded-full border border-slate-300 bg-card text-ink transition-colors hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600"
          >
            <X size={22} aria-hidden />
          </button>
        </div>

        <div className="rounded-lg border border-slate-200 bg-paper px-3 py-2">
          <p className="text-xs font-semibold text-ink">Context used</p>
          {contextError ? (
            <p role="alert" className="mt-1 text-xs text-red-600">
              {contextError}
            </p>
          ) : shownSources.length === 0 ? (
            <p className="mt-1 text-xs text-slate-500">
              No profile or diagnostic evidence on record yet, so answers come from this conversation only.
            </p>
          ) : (
            <p className="mt-1 text-xs text-slate-600">
              {shownSources.map(contextSourceLabel).join(" · ")}
              {context ? ` · ${context.chars} characters` : ""}
            </p>
          )}
          <p className="mt-1 text-xs text-slate-500">{context?.note ?? ASSISTANT_MEMORY_NOTE}</p>
        </div>

        <ul aria-label="Assistant conversation" className="flex flex-col gap-2">
          {messages.length === 0 ? (
            <li className="text-sm text-slate-500">
              Ask about your next step, your recorded gaps, or how to prepare for your target role.
            </li>
          ) : (
            messages.map((message, index) => (
              <li
                key={`${message.role}-${index}`}
                className={`rounded-lg px-3 py-2 text-sm ${
                  message.role === "user"
                    ? "bg-teal-50 text-ink"
                    : "border border-slate-200 bg-paper text-slate-700"
                }`}
              >
                <span className="block text-xs font-semibold text-slate-500">
                  {message.role === "user" ? "You" : "Assistant"}
                </span>
                <span className="mt-0.5 block whitespace-pre-wrap">{message.content}</span>
              </li>
            ))
          )}
        </ul>

        {error && (
          <p role="alert" className="text-sm text-red-600">
            {error}
          </p>
        )}

        <form onSubmit={onSend} className="mt-auto flex flex-col gap-2">
          <label htmlFor="assistant-message" className="text-sm font-medium text-ink">
            Your message
          </label>
          <textarea
            id="assistant-message"
            className="min-h-20 w-full rounded-lg border border-slate-300 bg-card p-3 text-sm text-ink placeholder:text-slate-400 focus:border-teal-600 focus:outline-none focus-visible:ring-2 focus-visible:ring-teal-600/30"
            value={draft}
            placeholder="What should I do this week?"
            onChange={(event) => setDraft(event.target.value)}
          />
          <Button type="submit" disabled={busy || !draft.trim()}>
            <Send size={16} aria-hidden />
            {busy ? "Thinking…" : "Send"}
          </Button>
        </form>
      </aside>
    </>
  );
}
