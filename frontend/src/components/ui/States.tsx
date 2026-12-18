import type { ReactNode } from "react";
import {
  AlertTriangle,
  Inbox,
  Loader2,
  RefreshCw,
  ShieldX,
  type LucideIcon,
} from "lucide-react";

import { cn } from "../../lib/cn";
import { Button } from "./Button";

export function InlineAlert({
  tone = "danger",
  title,
  children,
  className,
}: {
  tone?: "danger" | "warning" | "positive" | "neutral";
  title?: string;
  children: ReactNode;
  className?: string;
}) {
  const tones = {
    danger: "border-danger/20 bg-danger-soft text-danger",
    warning: "border-warning/20 bg-warning-soft text-warning",
    positive: "border-positive/20 bg-positive-soft text-positive",
    neutral: "border-line bg-panel text-muted",
  };
  return (
    <div
      role={tone === "danger" ? "alert" : "status"}
      className={cn(
        "rounded-[10px] border px-4 py-3 text-[13px] leading-6",
        tones[tone],
        className,
      )}
    >
      {title && <p className="mb-0.5 font-semibold">{title}</p>}
      {children}
    </div>
  );
}

export function FullPageLoader({ label = "Loading…" }: { label?: string }) {
  return (
    <div className="flex min-h-screen items-center justify-center bg-canvas">
      <div className="flex items-center gap-3 text-sm text-muted">
        <Loader2 className="size-5 animate-spin text-accent" aria-hidden />
        <span>{label}</span>
      </div>
    </div>
  );
}

export function PageSpinner({ label = "Loading…" }: { label?: string }) {
  return (
    <div className="flex items-center justify-center gap-2.5 py-16 text-sm text-muted">
      <Loader2 className="size-4 animate-spin text-accent" aria-hidden />
      <span>{label}</span>
    </div>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn("animate-pulse rounded-md bg-line/70", className)} />;
}

export function EmptyState({
  icon: Icon = Inbox,
  title,
  description,
  action,
  className,
}: {
  icon?: LucideIcon;
  title: string;
  description?: ReactNode;
  action?: ReactNode;
  className?: string;
}) {
  return (
    <div className={cn("flex flex-col items-center px-6 py-14 text-center", className)}>
      <div className="mb-4 flex size-12 items-center justify-center rounded-[12px] border border-line bg-panel text-muted shadow-[inset_0_1px_0_rgb(255_255_255/0.7)]">
        <Icon className="size-[19px]" aria-hidden />
      </div>
      <p className="font-display text-[14px] font-semibold text-ink">{title}</p>
      {description && (
        <p className="mt-1.5 max-w-sm text-[13px] leading-6 text-muted">{description}</p>
      )}
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

export function ErrorState({
  title = "Something went wrong",
  message,
  code,
  onRetry,
}: {
  title?: string;
  message: string;
  code?: string | null;
  onRetry?: () => void;
}) {
  return (
    <div className="flex flex-col items-center px-6 py-12 text-center">
      <div className="mb-4 flex size-12 items-center justify-center rounded-[12px] border border-danger/20 bg-danger-soft text-danger">
        <AlertTriangle className="size-[19px]" aria-hidden />
      </div>
      <p className="font-display text-[14px] font-semibold text-ink">{title}</p>
      <p className="mt-1.5 max-w-md text-[13px] leading-6 text-muted">{message}</p>
      {code && <p className="mt-2 font-mono text-[11px] text-muted/80">{code}</p>}
      {onRetry && (
        <Button
          variant="secondary"
          size="sm"
          className="mt-5"
          onClick={onRetry}
          leftIcon={<RefreshCw className="size-3.5" aria-hidden />}
        >
          Retry
        </Button>
      )}
    </div>
  );
}

export function AccessDenied() {
  return (
    <div className="flex min-h-[60vh] flex-col items-center justify-center px-6 text-center">
      <div className="mb-4 flex size-12 items-center justify-center rounded-xl border border-warning/20 bg-warning-soft text-warning">
        <ShieldX className="size-6" aria-hidden />
      </div>
      <h1 className="text-lg font-semibold tracking-tight text-ink">Owner access required</h1>
      <p className="mt-2 max-w-sm text-sm leading-6 text-muted">
        This area is restricted to the shop owner. Your staff account keeps the rest of the
        operations workspace.
      </p>
    </div>
  );
}
