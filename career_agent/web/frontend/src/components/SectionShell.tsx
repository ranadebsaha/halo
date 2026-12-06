import type { ReactNode } from "react";

interface SectionShellProps {
  title: string;
  description: string;
  children: ReactNode;
}

export default function SectionShell({ title, description, children }: SectionShellProps) {
  return (
    <main className="mx-auto w-full max-w-6xl px-4 py-8 sm:px-6">
      <h1 className="text-2xl font-semibold tracking-tight text-ink">{title}</h1>
      <p className="mt-1 mb-6 text-sm text-slate-500">{description}</p>
      <div className="grid gap-6 lg:grid-cols-2">{children}</div>
    </main>
  );
}
