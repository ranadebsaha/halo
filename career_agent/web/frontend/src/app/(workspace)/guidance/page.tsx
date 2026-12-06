"use client";

import { useState } from "react";

import SectionShell from "@/components/SectionShell";
import SourceContextPanel from "@/components/SourceContextPanel";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import Field, { CONTROL_CLASSES } from "@/components/ui/Field";
import { chat } from "@/lib/api";
import type { ChatMessage } from "@/lib/types";

export default function GuidancePage() {
  const [sourceContext, setSourceContext] = useState("");
  const [request, setRequest] = useState("");
  const [history, setHistory] = useState<ChatMessage[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    setBusy(true);
    const messages: ChatMessage[] = [...history, { role: "user", content: request }];
    try {
      const response = await chat({
        task: "career-guidance",
        messages,
        source_context: sourceContext,
      });
      setHistory([...messages, { role: "assistant", content: response.reply }]);
      setRequest("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Request failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <SectionShell
      title="Career Guidance"
      description="Ask for practical, evidence-grounded guidance. Replies cite only your source context."
    >
      <Card>
        <form onSubmit={onSubmit} className="flex flex-col gap-4">
          <SourceContextPanel value={sourceContext} onChange={setSourceContext} />
          <Field label="Your request">
            <textarea
              aria-label="Your request"
              className={CONTROL_CLASSES}
              rows={4}
              placeholder="e.g. How should I prepare for a graduate software engineer role?"
              value={request}
              onChange={(event) => setRequest(event.target.value)}
            />
          </Field>
          <Button type="submit" disabled={busy || !request.trim() || !sourceContext.trim()}>
            {busy ? "Generating…" : "Generate"}
          </Button>
          {error && <p role="alert" className="text-sm text-red-600">{error}</p>}
        </form>
      </Card>
      <Card aria-label="Chat output" className="flex flex-col gap-3">
        <h2 className="text-sm font-semibold text-ink">Conversation</h2>
        {history.length === 0 && <p className="text-sm text-slate-500">No messages yet.</p>}
        {history.map((message, index) => (
          <div
            key={index}
            className={
              message.role === "user"
                ? "self-end rounded-lg bg-teal-50 px-4 py-2 text-sm text-ink"
                : "self-start rounded-lg bg-slate-100 px-4 py-2 text-sm text-ink"
            }
          >
            <span className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-500">
              {message.role === "user" ? "You" : "Agent"}
            </span>
            {message.content}
          </div>
        ))}
      </Card>
    </SectionShell>
  );
}
