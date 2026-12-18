import { beforeEach, describe, expect, it } from "vitest";

import {
  SESSION_STORAGE_KEY,
  clearSession,
  isSessionExpired,
  readSession,
  writeSession,
  type Session,
} from "./session";

const session: Session = {
  token: "test-token",
  user: {
    id: 1,
    name: "Ayesha Khan",
    email: "owner@aveniqstore.com",
    role: "OWNER",
    shop_id: 1,
    is_active: true,
  },
  shop: { id: 1, shop_name: "Demo Shop", currency: "PKR", owner_id: 1 },
  expiresAt: null,
};

describe("session storage", () => {
  beforeEach(() => window.localStorage.clear());

  it("round-trips a valid session", () => {
    writeSession(session);
    expect(readSession()).toEqual(session);
  });

  it("discards corrupt JSON instead of crashing the app", () => {
    window.localStorage.setItem(SESSION_STORAGE_KEY, "{not-json");
    expect(readSession()).toBeNull();
    expect(window.localStorage.getItem(SESSION_STORAGE_KEY)).toBeNull();
  });

  it("rejects structurally invalid sessions", () => {
    window.localStorage.setItem(SESSION_STORAGE_KEY, JSON.stringify({ token: "" }));
    expect(readSession()).toBeNull();
  });

  it("clears the session", () => {
    writeSession(session);
    clearSession();
    expect(readSession()).toBeNull();
  });

  it("detects expiry only when an expiry exists", () => {
    expect(isSessionExpired(session, Date.now())).toBe(false);
    expect(isSessionExpired({ ...session, expiresAt: 1_000 }, 2_000)).toBe(true);
  });
});
