import type { ReactNode } from "react";
import { Navigate, Outlet, useLocation } from "react-router-dom";

import { FullPageLoader, AccessDenied } from "../components/ui/States";
import { useAuth } from "./useAuth";

export function RequireAuth() {
  const { status, session, expired } = useAuth();
  const location = useLocation();

  if (status === "loading") {
    return <FullPageLoader label="Restoring your workspace…" />;
  }
  if (!session) {
    return (
      <Navigate
        to="/login"
        replace
        state={{
          from: `${location.pathname}${location.search}`,
          expired,
        }}
      />
    );
  }
  return <Outlet />;
}

export function RequireOwner({ children }: { children: ReactNode }) {
  const { session } = useAuth();
  if (session?.user.role !== "OWNER") {
    return <AccessDenied />;
  }
  return <>{children}</>;
}
