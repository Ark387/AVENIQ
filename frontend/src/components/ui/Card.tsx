import type { HTMLAttributes, ReactNode } from "react";

import { cn } from "../../lib/cn";

export function Card({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        "rounded-[14px] border border-line bg-surface shadow-card",
        "transition-shadow duration-200",
        className,
      )}
      {...props}
    />
  );
}

export function CardHeader({
  title,
  description,
  actions,
  className,
  accent = false,
}: {
  title: ReactNode;
  description?: ReactNode;
  actions?: ReactNode;
  className?: string;
  accent?: boolean;
}) {
  return (
    <div
      className={cn(
        "relative flex flex-wrap items-start justify-between gap-3 px-5 py-4",
        "border-b border-line/85",
        className,
      )}
    >
      {accent && (
        <span className="rule-brass absolute inset-x-5 top-0 h-px" aria-hidden />
      )}
      <div className="min-w-0">
        <h2 className="font-display text-[13.5px] font-semibold leading-5 text-ink">{title}</h2>
        {description && (
          <p className="mt-0.5 text-[12px] leading-5 text-muted">{description}</p>
        )}
      </div>
      {actions && <div className="flex shrink-0 items-center gap-2">{actions}</div>}
    </div>
  );
}

export function CardBody({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("px-5 py-4", className)} {...props} />;
}

export function CardFooter({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn("border-t border-line/85 px-5 py-3", className)}
      {...props}
    />
  );
}
