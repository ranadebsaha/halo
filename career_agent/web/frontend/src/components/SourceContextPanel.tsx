"use client";

import Field, { CONTROL_CLASSES } from "@/components/ui/Field";

interface SourceContextPanelProps {
  value: string;
  onChange: (value: string) => void;
}

export default function SourceContextPanel({ value, onChange }: SourceContextPanelProps) {
  return (
    <Field label="Source context" hint="Required — the agent cites only this material.">
      <textarea
        aria-label="Source context"
        id="source-context"
        className={CONTROL_CLASSES}
        rows={6}
        placeholder="Paste the supplied job descriptions, course/event details, playlist links, or recruiter mail here."
        value={value}
        onChange={(event) => onChange(event.target.value)}
      />
    </Field>
  );
}
