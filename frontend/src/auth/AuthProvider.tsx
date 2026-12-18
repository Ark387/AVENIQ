import { useCallback, useEffect, useMemo, useState, type ReactNode } from "react";

import { fetchMe } from "../api/auth";
import { ApiError } from "../api/client";
import type { TokenResponse } from "../api/types";
import { AuthContext, type AuthContextValue } from "./context";
import {
  SESSION_STORAGE_KEY,
  clearSession,
  isSessionExpired,
  readSession,
  writeSession,
  type Session,
} from "./session";

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(() => readSession());
  const [status, setStatus] = useState<AuthContextValue["status"]>(() =>
    readSession() ? "loading" : "ready",
  );
  const [expired, setExpired] = useState(false);

  // Validate a stored token once; network failures keep the local session so
  // individual screens can surface their own errors.
  useEffect(() => {
    const stored = readSession();
    if (!stored) return;
    if (isSessionExpired(stored)) {
      clearSession();
      setSession(null);
      setExpired(true);
      setStatus("ready");
      return;
    }

    let active = true;
    fetchMe()
      .then(({ user, shop }) => {
        if (!active) return;
        const next: Session = { ...stored, user, shop };
        writeSession(next);
        setSession(next);
      })
      .catch((error: unknown) => {
        if (!active) return;
        if (error instanceof ApiError && (error.status === 401 || error.status === 403)) {
          clearSession();
          setSession(null);
          setExpired(true);
        }
      })
      .finally(() => {
        if (active) setStatus("ready");
      });

    return () => {
      active = false;
    };
  }, []);

  // A 401 from any API call ends the session; ProtectedRoute handles the redirect.
  useEffect(() => {
    const onUnauthorized = () => {
      clearSession();
      setSession(null);
      setExpired(true);
    };
    const onStorage = (event: StorageEvent) => {
      if (event.key !== SESSION_STORAGE_KEY) return;
      const next = readSession();
      setSession(next);
      if (!next) setExpired(true);
    };
    window.addEventListener("aveniq:unauthorized", onUnauthorized);
    window.addEventListener("storage", onStorage);
    return () => {
      window.removeEventListener("aveniq:unauthorized", onUnauthorized);
      window.removeEventListener("storage", onStorage);
    };
  }, []);

  const signIn = useCallback((payload: TokenResponse) => {
    const next: Session = {
      token: payload.access_token,
      user: payload.user,
      shop: payload.shop,
      expiresAt:
        typeof payload.expires_in === "number"
          ? Date.now() + payload.expires_in * 1000
          : null,
    };
    writeSession(next);
    setSession(next);
    setExpired(false);
  }, []);

  const signOut = useCallback(() => {
    clearSession();
    setSession(null);
    setExpired(false);
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({ status, session, expired, signIn, signOut }),
    [status, session, expired, signIn, signOut],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
