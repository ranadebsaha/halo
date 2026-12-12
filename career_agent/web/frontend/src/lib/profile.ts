import type { ResumeMetadataRecord } from "./api";

// Task 15: one typed profile-draft shape shared by the multi-step setup form,
// the review screen, the autosaved draft, and (in Task 16) a future
// server-generated resume-extraction draft. Provenance is NOT part of the
// draft: the client cannot label data as resume-extracted; the server stamps
// provenance on read.

export type WorkMode = "On-site" | "Hybrid" | "Remote" | "Flexible";
export type ExperienceLevel = "fresher" | "experienced";

export interface EducationEntry {
  institution: string;
  degree: string | null;
  branch: string | null;
  start_year: string | null;
  end_year: string | null;
  grade: string | null;
}

export interface ExperienceEntry {
  kind: "employment" | "internship";
  organization: string;
  role: string;
  location: string | null;
  start_date: string | null;
  end_date: string | null;
  is_current: boolean;
  description: string | null;
}

export interface ProjectEntry {
  title: string;
  description: string | null;
  technologies: string | null;
  url: string | null;
}

export interface CertificationEntry {
  title: string;
  issuer: string | null;
  issue_date: string | null;
  url: string | null;
}

export interface AchievementEntry {
  title: string;
  description: string | null;
  date: string | null;
  url: string | null;
}

export interface ProfileLink {
  label: string;
  url: string;
}

export interface ProfileDraft {
  full_name: string | null;
  location: string | null;
  experience_level: ExperienceLevel | null;
  goal: string | null;
  work_mode: WorkMode | null;
  target_roles: string[];
  target_companies: string[];
  preferred_locations: string[];
  education: EducationEntry[];
  experience: ExperienceEntry[];
  skills: string[];
  projects: ProjectEntry[];
  certifications: CertificationEntry[];
  achievements: AchievementEntry[];
  links: ProfileLink[];
}

type WithProvenance<T> = T & { provenance: string };

// What the server returns: the draft shape with server-stamped provenance on
// every entry, plus review metadata. In Task 15 provenance is always "manual".
export interface ReviewedProfile {
  full_name: string | null;
  headline: string | null;
  location: string | null;
  goal: string | null;
  work_mode: WorkMode | null;
  experience_level: ExperienceLevel | null;
  preparation_focus: string | null;
  target_roles: string[];
  target_companies: string[];
  preferred_locations: WithProvenance<{ value: string }>[];
  education: WithProvenance<EducationEntry>[];
  experience: WithProvenance<ExperienceEntry>[];
  skills: WithProvenance<{ value: string }>[];
  projects: WithProvenance<ProjectEntry>[];
  certifications: WithProvenance<CertificationEntry>[];
  achievements: WithProvenance<AchievementEntry>[];
  links: WithProvenance<ProfileLink>[];
  reviewed_at: string | null;
  resume: ResumeMetadataRecord | null;
}

export function emptyDraft(): ProfileDraft {
  return {
    full_name: null,
    location: null,
    experience_level: null,
    goal: null,
    work_mode: null,
    target_roles: [],
    target_companies: [],
    preferred_locations: [],
    education: [],
    experience: [],
    skills: [],
    projects: [],
    certifications: [],
    achievements: [],
    links: [],
  };
}

export function normalizeText(value: string): string {
  return value.trim().replace(/\s+/g, " ");
}

// Case-insensitive duplicate check used for skills, roles, companies, locations.
export function hasDuplicate(list: readonly string[], value: string): boolean {
  const key = normalizeText(value).toLowerCase();
  return list.some((item) => item.toLowerCase() === key);
}

export const MAX_PREFERRED_LOCATIONS = 5;

export function canAddLocation(list: readonly string[], value: string): string | null {
  const normalized = normalizeText(value);
  if (!normalized) return "Enter a location.";
  if (list.length >= MAX_PREFERRED_LOCATIONS) return `You can save at most ${MAX_PREFERRED_LOCATIONS} preferred locations.`;
  if (hasDuplicate(list, normalized)) return `"${normalized}" is already in your list.`;
  return null;
}

export function isHttpsUrl(value: string): boolean {
  try {
    const url = new URL(value);
    return url.protocol === "https:" && Boolean(url.hostname);
  } catch {
    return false;
  }
}

// Prefill the editor from an already-reviewed profile (Edit profile action)
// without resetting the server-owned onboarding state.
export function draftFromReviewed(profile: ReviewedProfile): ProfileDraft {
  const strip = <T>(entries: WithProvenance<T>[]): T[] =>
    entries.map(({ provenance, ...rest }) => {
      void provenance; // server-stamped; stripped from the editable draft
      return rest as T;
    });
  return {
    full_name: profile.full_name,
    location: profile.location,
    experience_level: profile.experience_level,
    goal: profile.goal,
    work_mode: profile.work_mode,
    target_roles: [...profile.target_roles],
    target_companies: [...profile.target_companies],
    preferred_locations: profile.preferred_locations.map((l) => l.value),
    education: strip(profile.education),
    experience: strip(profile.experience),
    skills: profile.skills.map((s) => s.value),
    projects: strip(profile.projects),
    certifications: strip(profile.certifications),
    achievements: strip(profile.achievements),
    links: strip(profile.links),
  };
}

// --- Task 16: server-owned resume extraction draft ---

export interface ExtractionProvenance {
  source: "resume";
  run: string;
}

export interface ExtractionField<T> {
  value: T;
  provenance: ExtractionProvenance;
  warning: string | null;
}

export interface ResumeExtraction {
  status: string;
  mock: boolean;
  run_id: string;
  resume: {
    file_name: string;
    file_type: string;
    size_bytes: number;
    extraction_status: string;
  };
  parser_version: string;
  schema_version: string;
  created_at: string;
  expires_at: string;
  name_mismatch?: boolean;
  fields: {
    full_name: ExtractionField<string | null>;
    location: ExtractionField<string | null>;
    experience_level: ExtractionField<ExperienceLevel | null>;
    links: ExtractionField<ProfileLink>[];
    education: ExtractionField<EducationEntry>[];
    experience: ExtractionField<ExperienceEntry>[];
    skills: ExtractionField<string>[];
    projects: ExtractionField<ProjectEntry>[];
    certifications: ExtractionField<CertificationEntry>[];
    achievements: ExtractionField<AchievementEntry>[];
  };
}

// Honest per-value marks shown on the review screen.
export type FieldMark = "resume" | "uncertain" | "manual" | "missing";

export interface FieldMarks {
  scalars: Partial<Record<"full_name" | "location" | "experience_level", FieldMark>>;
  sections: Partial<Record<"links" | "education" | "experience" | "skills" | "projects" | "certifications" | "achievements", FieldMark[]>>;
}

export function emptyMarks(): FieldMarks {
  return { scalars: {}, sections: {} };
}

function entryKey(value: unknown): string {
  return JSON.stringify(value).toLowerCase();
}

// Merge a server extraction into the editable draft. Manual values already in
// the draft win; resume values only fill what is empty or append non-duplicate
// entries. Returns the new draft plus per-value marks. Unknown values stay empty.
export function applyExtraction(draft: ProfileDraft, ext: ResumeExtraction): { draft: ProfileDraft; marks: FieldMarks } {
  const next: ProfileDraft = { ...draft, links: [...draft.links] };
  const marks = emptyMarks();
  const fields = ext.fields;

  const scalars = {
    full_name: fields.full_name,
    location: fields.location,
    experience_level: fields.experience_level,
  } as const;
  const scalarTarget = next as unknown as Record<string, unknown>;
  for (const key of ["full_name", "location", "experience_level"] as const) {
    const field = scalars[key];
    if (field.value && !next[key]) {
      scalarTarget[key] = field.value;
      marks.scalars[key] = field.warning ? "uncertain" : "resume";
    } else if (next[key]) {
      marks.scalars[key] = "manual";
    } else {
      marks.scalars[key] = "missing";
    }
  }

  const sections = {
    links: fields.links,
    education: fields.education,
    experience: fields.experience,
    skills: fields.skills,
    projects: fields.projects,
    certifications: fields.certifications,
    achievements: fields.achievements,
  } as const;

  for (const key of Object.keys(sections) as (keyof typeof sections)[]) {
    const extracted = sections[key];
    const current = next[key] as unknown[];
    const existing = new Set(current.map(entryKey));
    const merged = [...current];
    const sectionMarks: FieldMark[] = current.map(() => "manual");
    for (const entry of extracted) {
      if (!existing.has(entryKey(entry.value))) {
        existing.add(entryKey(entry.value));
        merged.push(entry.value);
        sectionMarks.push(entry.warning ? "uncertain" : "resume");
      }
    }
    (next as unknown as Record<string, unknown>)[key] = merged;
    marks.sections[key] = sectionMarks;
  }
  return { draft: next, marks };
}

// Chip label for a mark; "resume" values still need the user's review.
export function markLabel(mark: FieldMark): string {
  switch (mark) {
    case "resume":
      return "From resume · needs review";
    case "uncertain":
      return "Uncertain — please verify";
    case "manual":
      return "Manually entered";
    case "missing":
      return "Missing — add manually";
  }
}
