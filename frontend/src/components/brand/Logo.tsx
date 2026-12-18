import { cn } from "../../lib/cn";

/**
 * The supplied AVENIQ logo. Both files are transparent PNGs derived from the
 * original artwork, so the mark sits cleanly on light and dark surfaces.
 */
export function LogoMark({ className }: { className?: string }) {
  return (
    <img
      src="/brand/aveniq-mark.png"
      alt=""
      aria-hidden
      draggable={false}
      className={cn("h-8 w-auto shrink-0 select-none object-contain", className)}
    />
  );
}

/** Full lockup: emblem, wordmark and tagline. Needs a dark surface. */
export function BrandLockup({ className }: { className?: string }) {
  return (
    <img
      src="/brand/aveniq-logo.png"
      alt="AVENIQ — AI solutions. Smarter tomorrow."
      draggable={false}
      className={cn("h-auto w-[260px] select-none", className)}
    />
  );
}

export function Logo({
  inverted = false,
  compact = false,
}: {
  inverted?: boolean;
  compact?: boolean;
}) {
  return (
    <div className="flex items-center gap-2.5">
      <LogoMark />
      {!compact && (
        <div className="leading-none">
          <p
            className={cn(
              "font-display text-[15px] font-semibold tracking-[0.16em]",
              inverted ? "text-white" : "text-ink",
            )}
          >
            AVENIQ
          </p>
          <p
            className={cn(
              "mt-1 text-[10.5px] font-medium tracking-[0.01em]",
              inverted ? "text-sidebar-muted" : "text-muted",
            )}
          >
            Retail operations
          </p>
        </div>
      )}
    </div>
  );
}
