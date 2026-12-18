import type { AuthUser, Shop } from "../api/types";

export interface Session {
  token: string;
  user: AuthUser;
  shop: Shop;
  /** Epoch milliseconds; null when the API did not provide an expiry. */
  expiresAt: number | null;
}

export const SESSION_STORAGE_KEY = "aveniq.session.v1";

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

export function isSession(value: unknown): value is Session {
  if (!isRecord(value)) return false;
  if (typeof value.token !== "string" || value.token.length === 0) return false;
  if (!isRecord(value.user) || typeof value.user.id !== "number") return false;
  if (!isRecord(value.shop) || typeof value.shop.id !== "number") return false;
  return true;
}

export function readSession(): Session | null {
  if (typeof window === "undefined") return null;
  const raw = window.localStorage.getItem(SESSION_STORAGE_KEY);
  if (!raw) return null;
  try {
    const parsed: unknown = JSON.parse(raw);
    if (!isSession(parsed)) {
      window.localStorage.removeItem(SESSION_STORAGE_KEY);
      return null;
    }
    return parsed;
  } catch {
    window.localStorage.removeItem(SESSION_STORAGE_KEY);
    return null;
  }
}

export function writeSession(session: Session): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(SESSION_STORAGE_KEY, JSON.stringify(session));
  } catch {
    // Storage can be unavailable in private mode; the in-memory session still works.
  }
}

export function clearSession(): void {
  if (typeof window === "undefined") return;
  window.localStorage.removeItem(SESSION_STORAGE_KEY);
}

export function getSession(): Session | null {
  return readSession();
}

export function isSessionExpired(session: Session, now = Date.now()): boolean {
  return session.expiresAt !== null && session.expiresAt <= now;
}
