import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it } from "vitest";

import { AuthContext, type AuthContextValue } from "./context";
import { RequireAuth, RequireOwner } from "./RequireAuth";
import type { Session } from "./session";

const ownerSession: Session = {
  token: "owner-token",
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

function authValue(overrides: Partial<AuthContextValue> = {}): AuthContextValue {
  return {
    status: "ready",
    session: ownerSession,
    expired: false,
    signIn: () => undefined,
    signOut: () => undefined,
    ...overrides,
  };
}

function renderProtected(value: AuthContextValue) {
  return render(
    <AuthContext.Provider value={value}>
      <MemoryRouter initialEntries={["/orders"]}>
        <Routes>
          <Route element={<RequireAuth />}>
            <Route path="/orders" element={<div>Orders workspace</div>} />
          </Route>
          <Route path="/login" element={<div>Login screen</div>} />
        </Routes>
      </MemoryRouter>
    </AuthContext.Provider>,
  );
}

describe("protected routes", () => {
  it("redirects anonymous visitors to login", () => {
    renderProtected(authValue({ session: null }));
    expect(screen.getByText("Login screen")).toBeInTheDocument();
  });

  it("shows a loader while restoring a session", () => {
    renderProtected(authValue({ status: "loading" }));
    expect(screen.getByText(/restoring your workspace/i)).toBeInTheDocument();
  });

  it("renders the requested page for an authenticated user", () => {
    renderProtected(authValue());
    expect(screen.getByText("Orders workspace")).toBeInTheDocument();
  });

  it("blocks owner-only pages for staff", () => {
    const staff: Session = {
      ...ownerSession,
      user: { ...ownerSession.user, id: 2, role: "STAFF", name: "Demo Staff" },
    };
    render(
      <AuthContext.Provider value={authValue({ session: staff })}>
        <MemoryRouter>
          <RequireOwner>
            <div>Owner settings</div>
          </RequireOwner>
        </MemoryRouter>
      </AuthContext.Provider>,
    );
    expect(screen.getByText("Owner access required")).toBeInTheDocument();
    expect(screen.queryByText("Owner settings")).not.toBeInTheDocument();
  });
});
