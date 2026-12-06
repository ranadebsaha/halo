import { CalendarCheck, FileText, Route } from "lucide-react";

import AuthCta from "@/components/AuthCta";
import Card from "@/components/ui/Card";

const STEPS = [
  {
    icon: FileText,
    title: "Resume and goals",
    body: "Add your resume and state the role you are aiming for. The workspace keeps your target roles and preparation focus editable.",
  },
  {
    icon: Route,
    title: "Diagnostics and roadmap",
    body: "Answer a few scenario-based questions, see exact skill gaps against real job descriptions, and follow a small evidence-backed roadmap.",
  },
  {
    icon: CalendarCheck,
    title: "Opportunities and activity tracking",
    body: "Track applications and events on a calendar, triage recruiter mail with a 48-hour checklist, and draft LinkedIn and X updates after a genuine milestone.",
  },
] as const;

export default function LandingPage() {
  return (
    <div className="mx-auto w-full max-w-6xl px-4 sm:px-6">
      <section aria-labelledby="hero-heading" className="py-16 sm:py-20">
        <h1 id="hero-heading" className="max-w-3xl text-3xl font-semibold tracking-tight text-ink">
          A grounded career workspace, not another chat window.
        </h1>
        <p className="mt-4 max-w-2xl text-base text-slate-600">
          RDS Career Atlas turns your resume and a concrete goal into a practical plan — matching you against
          real job descriptions, pointing only at learning resources you supply, and keeping every
          application, event, and recruiter mail in one calm place.
        </p>
        <div className="mt-8">
          <AuthCta />
          <p className="mt-2 text-xs text-slate-500">
            Sign-in uses your Google account. You will be redirected to Google to authorize this application.
          </p>
        </div>
      </section>

      <section aria-labelledby="workflow-heading" className="pb-16">
        <h2 id="workflow-heading" className="text-2xl font-semibold tracking-tight text-ink">
          How it works
        </h2>
        <div className="mt-6 grid gap-4 md:grid-cols-3">
          {STEPS.map((step, index) => (
            <Card key={step.title}>
              <step.icon size={20} aria-hidden className="text-teal-700" />
              <h3 className="mt-3 text-base font-semibold text-ink">
                <span className="mr-2 font-mono text-xs text-slate-500">{String(index + 1).padStart(2, "0")}</span>
                {step.title}
              </h3>
              <p className="mt-1 text-sm text-slate-600">{step.body}</p>
            </Card>
          ))}
        </div>
      </section>

      <section aria-labelledby="safety-heading" className="pb-16">
        <Card>
          <h2 id="safety-heading" className="text-lg font-semibold text-ink">
            Grounded by construction
          </h2>
          <p className="mt-2 max-w-3xl text-sm text-slate-600">
            The agent never invents a job, link, course, event, or outcome, and it makes no hiring,
            selection, salary, visa, admission, or interview guarantee. Every job, resource, deadline,
            and URL it shows comes from verified source context you supply — nothing is model-invented.
          </p>
        </Card>
      </section>

      <section aria-labelledby="privacy-heading" className="pb-20">
        <Card>
          <h2 id="privacy-heading" className="text-lg font-semibold text-ink">
            Private and local-first
          </h2>
          <p className="mt-2 max-w-3xl text-sm text-slate-600">
            This is a private, local-first prototype: your data stays scoped to your own account on the
            local server, and provider keys or credentials never reach the browser.
          </p>
        </Card>
      </section>
    </div>
  );
}
