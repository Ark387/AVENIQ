import { useState, type FormEvent } from "react";
import {
  ArrowRight,
  Boxes,
  Eye,
  EyeOff,
  Lock,
  Mail,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";

import { login as loginRequest } from "../api/auth";
import { errorMessage } from "../api/client";
import { useAuth } from "../auth/useAuth";
import { BrandLockup } from "../components/brand/Logo";
import { Button } from "../components/ui/Button";
import { Field, Input } from "../components/ui/Field";
import { InlineAlert } from "../components/ui/States";

interface LoginState {
  from?: string;
  expired?: boolean;
}

const PROOF_POINTS = [
  {
    icon: Sparkles,
    title: "Agentic operations",
    copy: "Ask for an order, a Khata entry or a daily report in plain language.",
  },
  {
    icon: ShieldCheck,
    title: "Owner-controlled actions",
    copy: "Every money- or stock-moving action waits for an explicit owner decision.",
  },
  {
    icon: Boxes,
    title: "One source of truth",
    copy: "Orders, credit and stock stay in the same database your reports use.",
  },
];

export default function LoginPage() {
  const { session, signIn } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const state = (location.state as LoginState | null) ?? null;
  const from = state?.from && state.from !== "/login" ? state.from : "/";

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (session) return <Navigate to={from} replace />;

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (submitting) return;
    if (!email.trim() || !password) {
      setError("Enter your email and password.");
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const payload = await loginRequest(email.trim(), password);
      signIn(payload);
      navigate(from, { replace: true });
    } catch (caught) {
      setError(errorMessage(caught));
    } finally {
      setSubmitting(false);
    }
  };

  const fillDemo = (role: "owner" | "staff") => {
    setEmail(role === "owner" ? "owner@aveniqstore.com" : "staff@aveniqstore.com");
    setPassword(role === "owner" ? "Owner123!" : "Staff123!");
    setError(null);
  };

  return (
    <div className="grid min-h-screen bg-canvas lg:grid-cols-[1.02fr_0.98fr]">
      <aside className="relative hidden flex-col justify-between overflow-hidden bg-sidebar px-12 py-11 lg:flex">
        <div className="grid-etch pointer-events-none absolute inset-0" aria-hidden />
        <div
          className="pointer-events-none absolute -left-24 top-1/4 size-[520px] rounded-full bg-[radial-gradient(circle,rgb(154_109_34/0.16),transparent_66%)]"
          aria-hidden
        />
        <div
          className="pointer-events-none absolute -bottom-32 right-0 size-[460px] rounded-full bg-[radial-gradient(circle,rgb(11_107_95/0.35),transparent_68%)]"
          aria-hidden
        />

        <div className="relative">
          <BrandLockup className="w-[330px]" />
        </div>

        <div className="relative max-w-[430px]">
          <span className="rule-brass block h-px w-24" aria-hidden />
          <h1 className="mt-6 font-display text-[44px] font-semibold leading-[1.06] tracking-[-0.03em] text-white">
            Run the shop.
            <br />
            Keep the control.
          </h1>
          <p className="mt-5 max-w-[38ch] text-[13.5px] leading-[1.75] text-sidebar-muted">
            Orders, customer credit, inventory and reporting in one workspace — with an
            agent that prepares the work and an owner who approves money-moving actions.
          </p>

          <ul className="mt-10 space-y-1">
            {PROOF_POINTS.map((point) => (
              <li
                key={point.title}
                className="flex gap-3 border-t border-white/[0.07] py-3.5 first:border-t-0 first:pt-0"
              >
                <span className="mt-0.5 flex size-7 shrink-0 items-center justify-center rounded-[7px] bg-white/[0.06] text-brass-soft ring-1 ring-inset ring-white/10">
                  <point.icon className="size-[15px]" aria-hidden />
                </span>
                <div>
                  <p className="text-[12.5px] font-medium text-white">{point.title}</p>
                  <p className="mt-0.5 max-w-[36ch] text-[11.5px] leading-5 text-sidebar-muted">
                    {point.copy}
                  </p>
                </div>
              </li>
            ))}
          </ul>
        </div>

        <p className="relative text-[11px] text-sidebar-muted/80">
          Local-first deployment · SQLite business records · Mock AI ready without keys
        </p>
      </aside>

      <main className="flex min-h-screen flex-col justify-center px-5 py-10 sm:px-10 lg:px-14">
        <div className="animate-rise mx-auto w-full max-w-[392px]">
          <div className="mb-9 inline-flex rounded-2xl bg-[#080d22] px-4 py-3 lg:hidden">
            <BrandLockup className="w-[210px]" />
          </div>

          <h2 className="font-display text-[27px] font-semibold leading-tight tracking-[-0.025em] text-ink">
            Open your workspace
          </h2>
          <p className="mt-2 text-[13px] leading-6 text-muted">
            Sign in with the owner or staff account for this shop.
          </p>

          <div className="mt-8 space-y-4">
            {state?.expired && !error && (
              <InlineAlert tone="warning" title="Session ended">
                Your session expired. Sign in again to continue where you left off.
              </InlineAlert>
            )}
            {error && <InlineAlert tone="danger">{error}</InlineAlert>}

            <form onSubmit={handleSubmit} className="space-y-4" noValidate>
              <Field label="Email" htmlFor="email">
                <div className="relative">
                  <Mail
                    className="pointer-events-none absolute left-3 top-1/2 size-[15px] -translate-y-1/2 text-muted/70"
                    aria-hidden
                  />
                  <Input
                    id="email"
                    name="email"
                    type="email"
                    autoComplete="email"
                    placeholder="owner@aveniqstore.com"
                    className="h-11 pl-9"
                    value={email}
                    onChange={(event) => setEmail(event.target.value)}
                    required
                  />
                </div>
              </Field>

              <Field label="Password" htmlFor="password">
                <div className="relative">
                  <Lock
                    className="pointer-events-none absolute left-3 top-1/2 size-[15px] -translate-y-1/2 text-muted/70"
                    aria-hidden
                  />
                  <Input
                    id="password"
                    name="password"
                    type={showPassword ? "text" : "password"}
                    autoComplete="current-password"
                    placeholder="••••••••"
                    className="h-11 pl-9 pr-10"
                    value={password}
                    onChange={(event) => setPassword(event.target.value)}
                    required
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((value) => !value)}
                    className="absolute right-2 top-1/2 -translate-y-1/2 rounded-md p-1.5 text-muted transition-colors hover:bg-panel hover:text-ink"
                    aria-label={showPassword ? "Hide password" : "Show password"}
                  >
                    {showPassword ? (
                      <EyeOff className="size-4" aria-hidden />
                    ) : (
                      <Eye className="size-4" aria-hidden />
                    )}
                  </button>
                </div>
              </Field>

              <Button
                type="submit"
                className="mt-3 h-11 w-full"
                loading={submitting}
              >
                {submitting ? "Signing in…" : "Sign in"}
                {!submitting && <ArrowRight className="size-4" aria-hidden />}
              </Button>
            </form>

            {import.meta.env.DEV && (
              <div className="rounded-[10px] border border-line bg-panel/70 px-3.5 py-3">
                <p className="text-[11px] font-medium text-muted">Demo accounts</p>
                <div className="mt-2 flex gap-2">
                  <Button variant="secondary" size="sm" onClick={() => fillDemo("owner")}>
                    Owner
                  </Button>
                  <Button variant="secondary" size="sm" onClick={() => fillDemo("staff")}>
                    Staff
                  </Button>
                </div>
                <p className="mt-2 text-[11px] leading-5 text-muted/80">
                  Fills the synthetic demo credentials from the local seed data.
                </p>
              </div>
            )}
          </div>

          <p className="mt-9 border-t border-line pt-4 text-[11px] leading-5 text-muted/85">
            Business writes always pass through the AVENIQ API. The interface never
            calculates balances or bypasses approvals.
          </p>
        </div>
      </main>
    </div>
  );
}
