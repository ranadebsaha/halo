import type { HTMLAttributes } from "react";

export default function Card({ className = "", ...props }: HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={`min-w-0 rounded-xl border border-slate-200 bg-card p-5 shadow-card ${className}`}
      {...props}
    />
  );
}
