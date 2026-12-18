import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { login } from "../api/auth";
import { ApiError } from "../api/client";
import { AuthProvider } from "../auth/AuthProvider";
import LoginPage from "./LoginPage";

vi.mock("../api/auth", () => ({
  login: vi.fn(),
  fetchMe: vi.fn(),
}));

const mockedLogin = vi.mocked(login);

const tokenPayload = {
  access_token: "signed-token",
  token_type: "bearer",
  expires_in: 480,
  user: {
    id: 1,
    name: "Ayesha Khan",
    email: "owner@aveniqstore.com",
    role: "OWNER" as const,
    shop_id: 1,
    is_active: true,
  },
  shop: { id: 1, shop_name: "Demo Shop", currency: "PKR", owner_id: 1 },
};

function renderLogin() {
  return render(
    <MemoryRouter initialEntries={[{ pathname: "/login", state: { from: "/orders" } }]}>
      <AuthProvider>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/orders" element={<div>Orders workspace</div>} />
        </Routes>
      </AuthProvider>
    </MemoryRouter>,
  );
}

describe("login", () => {
  beforeEach(() => {
    window.localStorage.clear();
    mockedLogin.mockReset();
  });

  it("signs in and returns to the requested route", async () => {
    mockedLogin.mockResolvedValue(tokenPayload);
    renderLogin();

    fireEvent.change(screen.getByLabelText("Email"), {
      target: { value: "owner@aveniqstore.com" },
    });
    fireEvent.change(screen.getByLabelText("Password"), {
      target: { value: "Owner123!" },
    });
    fireEvent.click(screen.getByRole("button", { name: /^sign in$/i }));

    expect(await screen.findByText("Orders workspace")).toBeInTheDocument();
    expect(window.localStorage.getItem("aveniq.session.v1")).toContain("signed-token");
  });

  it("shows the API error without redirecting", async () => {
    mockedLogin.mockRejectedValue(
      new ApiError("Invalid email or password", {
        status: 401,
        code: "invalid_credentials",
      }),
    );
    renderLogin();

    fireEvent.change(screen.getByLabelText("Email"), {
      target: { value: "owner@aveniqstore.com" },
    });
    fireEvent.change(screen.getByLabelText("Password"), {
      target: { value: "wrong" },
    });
    fireEvent.click(screen.getByRole("button", { name: /^sign in$/i }));

    expect(await screen.findByText("Invalid email or password")).toBeInTheDocument();
    expect(screen.queryByText("Orders workspace")).not.toBeInTheDocument();
  });

  it("validates required fields before calling the API", async () => {
    renderLogin();
    fireEvent.click(screen.getByRole("button", { name: /^sign in$/i }));
    expect(await screen.findByText("Enter your email and password.")).toBeInTheDocument();
    expect(mockedLogin).not.toHaveBeenCalled();
  });
});
