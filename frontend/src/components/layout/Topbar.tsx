import { useCallback } from "react";
import { CalendarDays, Menu } from "lucide-react";
import { useLocation } from "react-router-dom";

import { getLlmStatus } from "../../api/system";
import { useApi } from "../../lib/useApi";
import { todayLabel } from "../../lib/format";
import { Badge, StatusDot } from "../ui/Badge";
import { findNavTitle } from "./nav";

const MODE_LABELS: Record<string, string> = {
  mock: "Mock AI",
  groq: "Groq",
  gemini: "Gemini",
  auto: "Auto providers",
};

export function Topbar({ onMenu }: { onMenu: () => void }) {
  const location = useLocation();
  const title = findNavTitle(location.pathname);
  const loadStatus = useCallback(() => getLlmStatus(), []);
  const { data: status } = useApi(loadStatus);

  const mode = status?.effective_mode ?? "";
  const modeLabel = MODE_LABELS[mode] ?? (mode ? mode : null);

  return (
    <header className="sticky top-0 z-20 border-b border-line/80 bg-canvas/80 backdrop-blur-xl">
      <div className="flex h-[60px] items-center gap-3 px-4 sm:px-6 lg:px-8">
        <button
          type="button"
          onClick={onMenu}
          className="rounded-lg border border-line bg-surface p-2 text-muted shadow-[0_1px_1px_rgb(22_33_29/0.04)] transition-colors hover:text-ink lg:hidden"
          aria-label="Open navigation"
        >
          <Menu className="size-4" aria-hidden />
        </button>

        <div className="flex min-w-0 items-baseline gap-2.5">
          <span className="hidden text-[12px] text-muted sm:inline">Workspace</span>
          <span className="hidden text-line-strong sm:inline" aria-hidden>
            /
          </span>
          <p className="truncate font-display text-[13.5px] font-semibold text-ink">{title}</p>
        </div>

        <div className="ml-auto flex items-center gap-3">
          <span className="hidden items-center gap-1.5 text-[12px] text-muted md:flex">
            <CalendarDays className="size-3.5" aria-hidden />
            {todayLabel()}
          </span>
          {modeLabel && (
            <Badge tone={mode === "mock" ? "neutral" : "accent"} className="normal-case">
              <StatusDot tone={mode === "mock" ? "neutral" : "accent"} />
              {modeLabel}
            </Badge>
          )}
        </div>
      </div>
    </header>
  );
}
