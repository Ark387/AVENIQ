import type {
  InputHTMLAttributes,
  ReactNode,
  SelectHTMLAttributes,
  TextareaHTMLAttributes,
} from "react";

import { cn } from "../../lib/cn";

const CONTROL =
  "w-full rounded-[9px] border border-line-strong bg-surface px-3 text-[13px] text-ink " +
  "shadow-[0_1px_1px_rgb(22_33_29/0.03)] placeholder:text-muted/60 " +
  "transition-[border-color,box-shadow] duration-150 " +
  "hover:border-line-strong/80 focus:border-accent focus:outline-none " +
  "focus:ring-[3px] focus:ring-accent/12 disabled:cursor-not-allowed disabled:bg-panel disabled:text-muted";

export function Field({
  label,
  htmlFor,
  hint,
  error,
  children,
  className,
}: {
  label: string;
  htmlFor: string;
  hint?: ReactNode;
  error?: string | null;
  children: ReactNode;
  className?: string;
}) {
  return (
    <div className={cn("space-y-1.5", className)}>
      <label htmlFor={htmlFor} className="block text-[12px] font-medium text-ink/75">
        {label}
      </label>
      {children}
      {hint && !error && <p className="text-[11.5px] leading-5 text-muted">{hint}</p>}
      {error && (
        <p id={`${htmlFor}-error`} className="text-[11.5px] leading-5 text-danger">
          {error}
        </p>
      )}
    </div>
  );
}

export function Input({ className, ...props }: InputHTMLAttributes<HTMLInputElement>) {
  return <input className={cn(CONTROL, "h-10", className)} {...props} />;
}

export function Textarea({
  className,
  ...props
}: TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return <textarea className={cn(CONTROL, "min-h-24 resize-y py-2", className)} {...props} />;
}

export function Select({
  className,
  ...props
}: SelectHTMLAttributes<HTMLSelectElement>) {
  return <select className={cn(CONTROL, "h-10 pr-8", className)} {...props} />;
}
