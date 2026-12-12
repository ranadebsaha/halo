"use client";

import { FileText, Pencil } from "lucide-react";

import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import StatusChip from "@/components/ui/StatusChip";
import type { ResumeMetadataRecord } from "@/lib/api";
import { markLabel, type FieldMark, type FieldMarks, type ProfileDraft, type ResumeExtraction } from "@/lib/profile";

// Task 15/16 final step: one review screen with every section. Each value carries
// exactly one honest state — "From resume · needs review", "Uncertain — please
// verify", "Manually entered", or "Missing — add manually". A name is never marked
// verified; resume values become reviewed facts only on the user's confirmation.

function markChip(mark: FieldMark | undefined, hasValue: boolean) {
  const effective = mark ?? (hasValue ? "manual" : "missing");
  const tone = effective === "resume" ? "neutral" : effective === "uncertain" ? "warning" : effective === "manual" ? "positive" : "neutral";
  return <StatusChip tone={tone}>{markLabel(effective)}</StatusChip>;
}

function Row({
  label,
  value,
  onEdit,
  editLabel,
  mark,
}: {
  label: string;
  value: string | null;
  onEdit: () => void;
  editLabel?: string;
  mark?: FieldMark;
}) {
  return (
    <div className="flex items-center justify-between gap-3 border-b border-slate-100 py-2 last:border-0">
      <div className="min-w-0">
        <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</p>
        {value ? (
          <p className="mt-0.5 break-words text-sm text-ink">{value}</p>
        ) : (
          <p className="mt-0.5 text-sm text-slate-500">Missing — add manually</p>
        )}
      </div>
      <div className="flex shrink-0 items-center gap-2">
        {markChip(mark, Boolean(value))}
        <Button variant="secondary" onClick={onEdit}>
          <Pencil size={14} aria-hidden />
          {editLabel ?? "Edit"}
        </Button>
      </div>
    </div>
  );
}

function Section({ title, step, onEdit, children }: { title: string; step: number; onEdit: (step: number) => void; children: React.ReactNode }) {
  return (
    <Card>
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-base font-semibold text-ink">{title}</h2>
        <Button variant="secondary" onClick={() => onEdit(step)}>
          <Pencil size={14} aria-hidden />
          Edit section
        </Button>
      </div>
      <div className="mt-2">{children}</div>
    </Card>
  );
}

interface ReviewStepProps {
  draft: ProfileDraft;
  resume: ResumeMetadataRecord | null;
  extraction: ResumeExtraction | null;
  marks: FieldMarks | null;
  onEdit: (step: number) => void;
}

export default function ReviewStep({ draft, resume, extraction, marks, onEdit }: ReviewStepProps) {
  const list = (items: string[]) => (items.length > 0 ? items.join(", ") : null);
  const sectionMark = (section: keyof NonNullable<FieldMarks["sections"]>, index: number): FieldMark | undefined =>
    marks?.sections?.[section]?.[index];
  const scalarMark = (key: "full_name" | "location" | "experience_level"): FieldMark | undefined => marks?.scalars?.[key];
  return (
    <>
      <Section title="Resume" step={0} onEdit={onEdit}>
        <Row
          label="Resume file"
          value={
            extraction
              ? `${extraction.resume.file_name} — ${extraction.mock ? "mock extraction" : "extracted"} on the server; raw text never stored`
              : resume
                ? `${resume.file_name} — no extraction yet`
                : null
          }
          onEdit={() => onEdit(0)}
          editLabel={resume || extraction ? "Change" : "Add"}
          mark={extraction ? "resume" : undefined}
        />
      </Section>
      <Section title="Basic details & education" step={1} onEdit={onEdit}>
        <Row label="Full name" value={draft.full_name} onEdit={() => onEdit(1)} mark={scalarMark("full_name")} />
        <Row label="Current location" value={draft.location} onEdit={() => onEdit(1)} mark={scalarMark("location")} />
        <Row label="Experience level" value={draft.experience_level} onEdit={() => onEdit(1)} mark={scalarMark("experience_level")} />
        {draft.education.length === 0 && <Row label="Education" value={null} onEdit={() => onEdit(1)} />}
        {draft.education.map((e, i) => (
          <Row
            key={i}
            label={`Education ${i + 1}`}
            value={[e.institution, e.degree, e.branch, e.start_year && `from ${e.start_year}`, e.end_year && `to ${e.end_year}`, e.grade].filter(Boolean).join(" · ")}
            onEdit={() => onEdit(1)}
            mark={sectionMark("education", i)}
          />
        ))}
      </Section>
      <Section title="Experience & internships" step={2} onEdit={onEdit}>
        {draft.experience.length === 0 && <Row label="Experience" value={null} onEdit={() => onEdit(2)} editLabel="Add" />}
        {draft.experience.map((e, i) => (
          <Row
            key={i}
            label={`${e.kind === "internship" ? "Internship" : "Experience"} ${i + 1}`}
            value={`${e.role} · ${e.organization}${e.is_current ? " · current" : ""}`}
            onEdit={() => onEdit(2)}
            mark={sectionMark("experience", i)}
          />
        ))}
      </Section>
      <Section title="Skills, projects, certifications & achievements" step={3} onEdit={onEdit}>
        <Row label="Skills" value={list(draft.skills)} onEdit={() => onEdit(3)} mark={draft.skills.length ? sectionMark("skills", 0) : undefined} />
        {draft.projects.length === 0 && <Row label="Projects" value={null} onEdit={() => onEdit(3)} editLabel="Add" />}
        {draft.projects.map((p, i) => (
          <Row key={`p${i}`} label={`Project ${i + 1}`} value={`${p.title}${p.technologies ? ` — ${p.technologies}` : ""}`} onEdit={() => onEdit(3)} mark={sectionMark("projects", i)} />
        ))}
        {draft.certifications.length === 0 && <Row label="Certifications" value={null} onEdit={() => onEdit(3)} editLabel="Add" />}
        {draft.certifications.map((c, i) => (
          <Row key={`c${i}`} label={`Certification ${i + 1}`} value={`${c.title}${c.issuer ? ` — ${c.issuer}` : ""}`} onEdit={() => onEdit(3)} mark={sectionMark("certifications", i)} />
        ))}
        {draft.achievements.length === 0 && <Row label="Achievements" value={null} onEdit={() => onEdit(3)} editLabel="Add" />}
        {draft.achievements.map((a, i) => (
          <Row key={`a${i}`} label={`Achievement ${i + 1}`} value={a.title} onEdit={() => onEdit(3)} mark={sectionMark("achievements", i)} />
        ))}
        {draft.links.length > 0 && (
          <Row label="Profile links" value={draft.links.map((l) => `${l.label}: ${l.url}`).join(", ")} onEdit={() => onEdit(3)} mark={sectionMark("links", 0)} />
        )}
      </Section>
      <Section title="Career goal & preferences" step={4} onEdit={onEdit}>
        <Row label="Primary career goal" value={draft.goal} onEdit={() => onEdit(4)} />
        <Row label="Target roles" value={list(draft.target_roles)} onEdit={() => onEdit(4)} />
        <Row label="Target companies" value={list(draft.target_companies)} onEdit={() => onEdit(4)} />
        <Row label="Preferred work mode" value={draft.work_mode} onEdit={() => onEdit(4)} />
        <Row label="Preferred locations" value={list(draft.preferred_locations)} onEdit={() => onEdit(4)} />
      </Section>
      <Card>
        <p className="flex items-start gap-2 text-sm text-slate-500">
          <FileText size={16} aria-hidden className="mt-0.5 shrink-0 text-teal-700" />
          Values marked “From resume” come from your uploaded resume and still need your review; “Uncertain” values had
          ambiguous evidence. Everything remains editable, and nothing becomes part of your reviewed profile until you
          confirm below. You can go back to any step and edit or remove any value first.
        </p>
      </Card>
    </>
  );
}
