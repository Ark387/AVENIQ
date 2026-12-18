import type { ButtonHTMLAttributes, ReactNode } from "react";
import { Loader2 } from "lucide-react";

import { cn } from "../../lib/cn";

type Variant = "primary" | "secondary" | "ghost" | "danger" | "subtle" | "brass";
type Size = "sm" | "md";

const VARIANTS: Record<Variant, string> = {
  primary:
    "bg-accent text-white shadow-[0_1px_2px_rgb(8_82_73/0.4),0_8px_16px_-10px_rgb(8_82_73/0.7)] " +
    "ring-1 ring-inset ring-white/12 hover:bg-accent-strong " +
    "active:translate-y-px active:bg-accent-strong",
  secondary:
    "border border-line-strong bg-surface text-ink shadow-[0_1px_1px_rgb(22_33_29/0.04)] " +
    "hover:border-accent/45 hover:bg-panel active:translate-y-px",
  ghost: "text-muted hover:bg-panel hover:text-ink",
  danger:
    "bg-danger text-white ring-1 ring-inset ring-white/12 hover:bg-danger/92 active:translate-y-px",
  subtle: "bg-accent-soft text-accent-strong hover:bg-accent-soft/65",
  brass:
    "bg-brass-soft text-brass ring-1 ring-inset ring-brass/25 hover:bg-brass-soft/70 active:translate-y-px",
};

const SIZES: Record<Size, string> = {
  sm: "h-8 gap-1.5 px-2.5 text-xs",
  md: "h-10 gap-2 px-4 text-[13px]",
};

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  size?: Size;
  loading?: boolean;
  leftIcon?: ReactNode;
}

export function Button({
  variant = "primary",
  size = "md",
  loading = false,
  leftIcon,
  className,
  children,
  disabled,
  type = "button",
  ...props
}: ButtonProps) {
  return (
    <button
      type={type}
      disabled={disabled || loading}
      className={cn(
        "inline-flex items-center justify-center rounded-[9px] font-semibold tracking-[-0.006em]",
        "transition-[background-color,border-color,box-shadow,transform,color] duration-150",
        "disabled:pointer-events-none disabled:opacity-55",
        VARIANTS[variant],
        SIZES[size],
        className,
      )}
      {...props}
    >
      {loading ? <Loader2 className="size-4 animate-spin" aria-hidden /> : leftIcon}
      {children}
    </button>
  );
}
