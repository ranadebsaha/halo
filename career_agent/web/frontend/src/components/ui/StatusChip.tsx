import type { HTMLAttributes } from "react";

type ChipTone = "positive" | "warning" | "neutral";

const TONES: Record<ChipTone, string> = {
  positive: "border-emerald-600/40 bg-emerald-50 text-emerald-800",
  warning: "border-amber-600/40 bg-amber-50 text-amber-800",
  neutral: "border-slate-300 bg-slate-50 text-slate-600",
};

const TONES_ON_DARK: Record<ChipTone, string> = {
  positive: "border-emerald-400/50 bg-emerald-400/10 text-emerald-300",
  warning: "border-amber-400/50 bg-amber-400/10 text-amber-300",
  neutral: "border-white/20 bg-white/5 text-slate-300",
};

interface StatusChipProps extends HTMLAttributes<HTMLSpanElement> {
  tone: ChipTone;
  onDark?: boolean;
}

export default function StatusChip({ tone, onDark = false, className = "", ...props }: StatusChipProps) {
  const palette = onDark ? TONES_ON_DARK : TONES;
  return (
    <span
      className={`inline-flex shrink-0 items-center whitespace-nowrap rounded-full border px-3 py-1 text-xs font-semibold ${palette[tone]} ${className}`}
      {...props}
    />
  );
}
