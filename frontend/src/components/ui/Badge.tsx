import type { HTMLAttributes } from "react";

import { cn } from "../../lib/cn";

type Tone = "neutral" | "accent" | "positive" | "warning" | "danger" | "brass";

const TONES: Record<Tone, string> = {
  neutral: "bg-panel text-muted ring-line",
  accent: "bg-accent-soft text-accent-strong ring-accent/20",
  positive: "bg-positive-soft text-positive ring-positive/20",
  warning: "bg-warning-soft text-warning ring-warning/20",
  danger: "bg-danger-soft text-danger ring-danger/20",
  brass: "bg-brass-soft text-brass ring-brass/25",
};

interface BadgeProps extends HTMLAttributes<HTMLSpanElement> {
  tone?: Tone;
}

export function Badge({ tone = "neutral", className, ...props }: BadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-md px-2 py-[3px] text-[11px] font-medium capitalize",
        "ring-1 ring-inset [font-feature-settings:'ss01']",
        TONES[tone],
        className,
      )}
      {...props}
    />
  );
}

export function StatusDot({ tone = "neutral" }: { tone?: Tone }) {
  const colors: Record<Tone, string> = {
    neutral: "bg-muted",
    accent: "bg-accent",
    positive: "bg-positive",
    warning: "bg-warning",
    danger: "bg-danger",
    brass: "bg-brass",
  };
  return (
    <span
      className={cn("size-1.5 shrink-0 rounded-full ring-2 ring-current/10", colors[tone])}
      aria-hidden
    />
  );
}
