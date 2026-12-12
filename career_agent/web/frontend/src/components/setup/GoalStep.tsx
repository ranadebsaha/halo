"use client";

import { Target } from "lucide-react";

import Card from "@/components/ui/Card";
import Field, { CONTROL_CLASSES } from "@/components/ui/Field";
import MultiValueInput from "@/components/setup/MultiValueInput";
import SuggestInput from "@/components/setup/SuggestInput";
import { COMPANY_SUGGESTIONS, INDIAN_CITIES, LOCATION_CHOICES, ROLE_SUGGESTIONS, WORK_MODES } from "@/lib/suggestions";
import { MAX_PREFERRED_LOCATIONS, type ProfileDraft, type WorkMode } from "@/lib/profile";

// Task 15 step 5: career goal and preferences. preparation_focus is
// deliberately NOT asked here — the diagnostic derives preparation gaps later.
export default function GoalStep({ draft, onChange }: { draft: ProfileDraft; onChange: (draft: ProfileDraft) => void }) {
  function update<K extends keyof ProfileDraft>(key: K, value: ProfileDraft[K]) {
    onChange({ ...draft, [key]: value });
  }

  return (
    <>
      <Card>
        <div className="flex items-center gap-2">
          <Target size={18} aria-hidden className="text-teal-700" />
          <h2 className="text-base font-semibold text-ink">Career goal & preferences</h2>
        </div>
        <div className="mt-4 flex flex-col gap-4">
          <Field label="Primary career goal">
            <textarea
              aria-label="Primary career goal"
              className={CONTROL_CLASSES}
              rows={2}
              placeholder="e.g. Become a backend engineer at a product company"
              value={draft.goal ?? ""}
              onChange={(e) => update("goal", e.target.value || null)}
            />
          </Field>
          <MultiValueInput
            label="Target roles"
            values={draft.target_roles}
            suggestions={ROLE_SUGGESTIONS}
            onChange={(target_roles) => update("target_roles", target_roles)}
            hint="Technical and technical-sales suggestions are local UI help; add any role as free text."
            placeholder="e.g. Backend Engineer"
          />
          <MultiValueInput
            label="Target companies (optional)"
            values={draft.target_companies}
            suggestions={COMPANY_SUGGESTIONS}
            onChange={(target_companies) => update("target_companies", target_companies)}
            placeholder="e.g. Acme Corp"
          />
          <Field label="Preferred work mode">
            <div className="flex flex-wrap gap-2" role="radiogroup" aria-label="Preferred work mode">
              {WORK_MODES.map((mode: WorkMode) => (
                <button
                  key={mode}
                  type="button"
                  role="radio"
                  aria-checked={draft.work_mode === mode}
                  onClick={() => update("work_mode", mode)}
                  className={`min-h-11 rounded-lg border px-4 text-sm font-medium transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600 ${
                    draft.work_mode === mode ? "border-teal-600 bg-teal-50 text-teal-900" : "border-slate-300 bg-card text-ink hover:bg-slate-50"
                  }`}
                >
                  {mode}
                </button>
              ))}
            </div>
          </Field>
          <SuggestInput
            label="Current location"
            value={draft.location ?? ""}
            suggestions={INDIAN_CITIES}
            onChange={(v) => update("location", v || null)}
            placeholder="e.g. Bengaluru"
          />
          <MultiValueInput
            label={`Preferred locations (up to ${MAX_PREFERRED_LOCATIONS})`}
            values={draft.preferred_locations}
            suggestions={LOCATION_CHOICES}
            onChange={(preferred_locations) => update("preferred_locations", preferred_locations)}
            max={MAX_PREFERRED_LOCATIONS}
            hint="Includes 'Anywhere in India', 'Remote', and 'Flexible'. Duplicates are not allowed."
            placeholder="e.g. Hyderabad"
          />
        </div>
      </Card>
    </>
  );
}
