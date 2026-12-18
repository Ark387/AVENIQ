import { LogOut, X } from "lucide-react";
import { NavLink, useNavigate } from "react-router-dom";

import { useAuth } from "../../auth/useAuth";
import { initials, roleLabel } from "../../lib/format";
import { cn } from "../../lib/cn";
import { Logo } from "../brand/Logo";
import { navSections } from "./nav";

export function Sidebar({
  open,
  onClose,
}: {
  open: boolean;
  onClose: () => void;
}) {
  const { session, signOut } = useAuth();
  const navigate = useNavigate();
  if (!session) return null;

  const sections = navSections(session.user.role);

  const handleSignOut = () => {
    signOut();
    navigate("/login", { replace: true });
  };

  return (
    <>
      {open && (
        <button
          type="button"
          aria-label="Close navigation"
          className="fixed inset-0 z-40 bg-sidebar/60 backdrop-blur-[2px] lg:hidden"
          onClick={onClose}
        />
      )}
      <aside
        className={cn(
          "fixed inset-y-0 left-0 z-50 flex w-[264px] flex-col bg-sidebar transition-transform duration-200 ease-out lg:z-30 lg:translate-x-0",
          open ? "translate-x-0" : "-translate-x-full",
        )}
        aria-label="Primary navigation"
      >
        <div
          className="pointer-events-none absolute inset-x-0 top-0 h-64 bg-[radial-gradient(120%_100%_at_0%_0%,rgb(154_109_34/0.14),transparent_62%)]"
          aria-hidden
        />
        <div className="relative flex h-[68px] shrink-0 items-center justify-between border-b border-white/[0.06] px-5">
          <Logo inverted />
          <button
            type="button"
            onClick={onClose}
            className="rounded-md p-1.5 text-sidebar-muted hover:bg-white/5 hover:text-white lg:hidden"
            aria-label="Close navigation"
          >
            <X className="size-4" aria-hidden />
          </button>
        </div>

        <nav className="relative flex-1 space-y-7 overflow-y-auto px-3 pb-6 pt-5">
          {sections.map((section) => (
            <div key={section.label}>
              <p className="px-3 pb-2 text-[11px] font-medium text-sidebar-muted/70">
                {section.label}
              </p>
              <ul className="space-y-0.5">
                {section.items.map((item) => (
                  <li key={item.to}>
                    <NavLink
                      to={item.to}
                      end={item.end}
                      onClick={onClose}
                      className={({ isActive }) =>
                        cn(
                          "group relative flex items-center gap-2.5 rounded-lg px-3 py-[7px] text-[13px]",
                          "transition-colors duration-150",
                          isActive
                            ? "bg-sidebar-raised text-white shadow-[inset_0_1px_0_rgb(255_255_255/0.06)]"
                            : "text-sidebar-ink/70 hover:bg-white/[0.045] hover:text-white",
                        )
                      }
                    >
                      {({ isActive }) => (
                        <>
                          <span
                            className={cn(
                              "absolute inset-y-[7px] left-0 w-[2px] rounded-r-full bg-brass transition-opacity",
                              isActive ? "opacity-100" : "opacity-0",
                            )}
                            aria-hidden
                          />
                          <item.icon
                            className={cn(
                              "size-[17px] shrink-0 transition-colors",
                              isActive
                                ? "text-brass-soft"
                                : "text-sidebar-muted group-hover:text-sidebar-ink",
                            )}
                            aria-hidden
                          />
                          <span className="truncate font-medium">{item.label}</span>
                        </>
                      )}
                    </NavLink>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </nav>

        <div className="relative border-t border-white/[0.07] p-3">
          <div className="flex items-center gap-2.5 rounded-[10px] px-2 py-2">
            <span className="flex size-9 shrink-0 items-center justify-center rounded-full bg-sidebar-raised font-display text-[11px] font-semibold text-white ring-1 ring-white/12">
              {initials(session.user.name)}
            </span>
            <div className="min-w-0 flex-1">
              <p className="truncate text-[12.5px] font-medium text-white">
                {session.user.name}
              </p>
              <p className="truncate text-[11px] text-sidebar-muted">
                {roleLabel(session.user.role)} · {session.shop.shop_name}
              </p>
            </div>
            <button
              type="button"
              onClick={handleSignOut}
              className="rounded-md p-1.5 text-sidebar-muted transition-colors hover:bg-white/5 hover:text-white"
              aria-label="Sign out"
              title="Sign out"
            >
              <LogOut className="size-4" aria-hidden />
            </button>
          </div>
        </div>
      </aside>
    </>
  );
}
