import type { OnboardingState } from "./types";

// Client mirror of the server's current onboarding version contract (Task 15).
// The server remains the authority; these constants only map the persisted
// state to the setup route and its progress display.
export const ONBOARDING_STEPS = ["resume", "details", "experience", "skills", "goal", "review"] as const;

export type OnboardingStep = (typeof ONBOARDING_STEPS)[number];

export const ONBOARDING_SETUP_ROUTE = "/onboarding";

export const SETUP_STEP_LABELS: Record<OnboardingStep, string> = {
  resume: "Resume",
  details: "Basic & education details",
  experience: "Experience & internships",
  skills: "Skills, projects & more",
  goal: "Career goal & preferences",
  review: "Review & submit",
};

// Every current step is served by the existing /onboarding flow.
const SETUP_ROUTES: Record<string, string> = Object.fromEntries(
  ONBOARDING_STEPS.map((step) => [step, ONBOARDING_SETUP_ROUTE])
);

export function setupRouteForStep(step: string): string {
  return SETUP_ROUTES[step] ?? ONBOARDING_SETUP_ROUTE;
}

export function isSetupRoute(pathname: string): boolean {
  return pathname === ONBOARDING_SETUP_ROUTE || pathname.startsWith(`${ONBOARDING_SETUP_ROUTE}/`);
}

// "Step 2 of 6 · Basic & education details" for the focused setup shell.
export function setupProgress(state: OnboardingState): string {
  const index = ONBOARDING_STEPS.indexOf(state.step as OnboardingStep);
  const current = index >= 0 ? index + 1 : 1;
  const label = SETUP_STEP_LABELS[state.step as OnboardingStep] ?? state.step;
  return `Step ${current} of ${ONBOARDING_STEPS.length} · ${label}`;
}

export function stepIndex(step: string): number {
  const index = ONBOARDING_STEPS.indexOf(step as OnboardingStep);
  return index >= 0 ? index : 0;
}
