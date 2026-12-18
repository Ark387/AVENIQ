import { useCallback } from "react";
import {
  ArrowRight,
  ArrowUpRight,
  CheckCircle2,
  Database,
  Server,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { Link } from "react-router-dom";

import { getHealth, getLlmStatus } from "../api/system";
import { useAuth } from "../auth/useAuth";
import { moduleLinks } from "../components/layout/nav";
import { Badge, StatusDot } from "../components/ui/Badge";
import { Card, CardBody, CardHeader } from "../components/ui/Card";
import { ErrorState, Skeleton } from "../components/ui/States";
import { greetingForNow, roleLabel, todayLabel } from "../lib/format";
import { useApi } from "../lib/useApi";

function HeroStatus({ label, ok }: { label: string; ok: boolean | null }) {
  return (
    <span className="inline-flex items-center gap-2 rounded-md bg-white/[0.06] px-2.5 py-1 text-[11px] font-medium text-sidebar-ink ring-1 ring-inset ring-white/10">
      <span
        className={`size-1.5 rounded-full ${
          ok === null ? "bg-sidebar-muted" : ok ? "bg-emerald-400" : "bg-red-400"
        }`}
        aria-hidden
      />
      {label}
    </span>
  );
}

export default function OverviewPage() {
  const { session } = useAuth();
  const loadHealth = useCallback(() => getHealth(), []);
  const loadStatus = useCallback(() => getLlmStatus(), []);
  const health = useApi(loadHealth);
  const llm = useApi(loadStatus);

  if (!session) return null;
  const firstName = session.user.name.split(" ")[0];
  const apiOk = health.data
    ? health.data.status === "ok" && health.data.database === "ok"
    : null;
  const mode = llm.data?.effective_mode ?? null;

  return (
    <div className="space-y-6">
      <Card className="overflow-hidden border-0 bg-sidebar text-white shadow-card">
        <div className="relative p-6 sm:p-8">
          <div
            className="pointer-events-none absolute inset-0 opacity-[0.14]"
            style={{
              backgroundImage:
                "linear-gradient(to right, rgba(255,255,255,0.16) 1px, transparent 1px), linear-gradient(to bottom, rgba(255,255,255,0.16) 1px, transparent 1px)",
              backgroundSize: "64px 64px",
              maskImage: "radial-gradient(ellipse at 80% 10%, black 10%, transparent 65%)",
            }}
            aria-hidden
          />
          <div className="relative flex flex-col gap-7 lg:flex-row lg:items-end lg:justify-between">
            <div className="max-w-2xl">
              <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-accent-soft/80">
                Command center · {todayLabel()}
              </p>
              <h1 className="mt-3 text-3xl font-semibold tracking-tight text-white sm:text-[34px]">
                {greetingForNow()}, {firstName}.
              </h1>
              <p className="mt-2 text-sm leading-6 text-sidebar-muted">
                {session.shop.shop_name} · {roleLabel(session.user.role)} workspace ·{" "}
                {session.shop.currency}
              </p>
              <div className="mt-6 flex flex-wrap gap-2">
                <HeroStatus
                  label={
                    health.loading ? "Checking API" : apiOk ? "API connected" : "API degraded"
                  }
                  ok={health.loading ? null : apiOk}
                />
                <HeroStatus label={mode ? `${mode} AI` : "AI status"} ok={mode ? true : null} />
                <HeroStatus label="Owner approval enforced" ok />
              </div>
            </div>
            <Link
              to="/assistant"
              className="inline-flex h-11 shrink-0 items-center justify-center gap-2 rounded-lg bg-white px-4 text-sm font-semibold text-sidebar shadow-sm transition-colors hover:bg-white/90"
            >
              <Sparkles className="size-4" aria-hidden />
              Open AI assistant
              <ArrowRight className="size-4" aria-hidden />
            </Link>
          </div>
        </div>
      </Card>

      <div className="grid gap-6 lg:grid-cols-3">
        <section className="space-y-4 lg:col-span-2">
          <div>
            <h2 className="text-sm font-semibold tracking-tight text-ink">
              Operations workspace
            </h2>
            <p className="mt-0.5 text-xs text-muted">
              Every module reads and writes through the same business API.
            </p>
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            {moduleLinks().map((item) => (
              <Link
                key={item.to}
                to={item.to}
                className="group rounded-xl border border-line bg-surface p-4 shadow-card transition-colors hover:border-accent/40"
              >
                <div className="flex items-start justify-between gap-3">
                  <span className="flex size-9 items-center justify-center rounded-lg bg-accent-soft text-accent-strong">
                    <item.icon className="size-[18px]" aria-hidden />
                  </span>
                  <ArrowUpRight
                    className="size-4 text-muted/50 transition-colors group-hover:text-accent"
                    aria-hidden
                  />
                </div>
                <p className="mt-3 text-sm font-semibold text-ink">{item.label}</p>
                <p className="mt-1 text-xs leading-5 text-muted">{item.description}</p>
              </Link>
            ))}
          </div>
        </section>

        <aside className="space-y-4">
          <Card>
            <CardHeader
              title="System readiness"
              description="Live status from the API."
              actions={
                <Badge tone={apiOk ? "positive" : health.loading ? "neutral" : "danger"}>
                  <StatusDot
                    tone={apiOk ? "positive" : health.loading ? "neutral" : "danger"}
                  />
                  {health.loading ? "Checking" : apiOk ? "Ready" : "Degraded"}
                </Badge>
              }
            />
            <CardBody className="space-y-3">
              {health.error ? (
                <ErrorState
                  title="API unreachable"
                  message={health.error.message}
                  code={health.error.code}
                  onRetry={health.reload}
                />
              ) : health.loading ? (
                <div className="space-y-2.5">
                  <Skeleton className="h-4 w-full" />
                  <Skeleton className="h-4 w-4/5" />
                  <Skeleton className="h-4 w-3/5" />
                </div>
              ) : (
                <dl className="space-y-3 text-xs">
                  <div className="flex items-center justify-between gap-3">
                    <dt className="flex items-center gap-2 text-muted">
                      <Server className="size-3.5" aria-hidden /> API
                    </dt>
                    <dd className="font-medium text-ink">
                      {health.data?.app} v{health.data?.version}
                    </dd>
                  </div>
                  <div className="flex items-center justify-between gap-3">
                    <dt className="flex items-center gap-2 text-muted">
                      <Database className="size-3.5" aria-hidden /> Database
                    </dt>
                    <dd className="font-medium text-ink">
                      {health.data?.database === "ok" ? "SQLite ready" : "Unavailable"}
                    </dd>
                  </div>
                  <div className="flex items-center justify-between gap-3">
                    <dt className="flex items-center gap-2 text-muted">
                      <Sparkles className="size-3.5" aria-hidden /> AI mode
                    </dt>
                    <dd className="font-medium capitalize text-ink">
                      {llm.data?.effective_mode ?? "—"}
                    </dd>
                  </div>
                  <div className="flex items-center justify-between gap-3">
                    <dt className="text-muted">Provider</dt>
                    <dd className="font-medium capitalize text-ink">
                      {llm.data?.selected_provider ?? "—"}
                    </dd>
                  </div>
                </dl>
              )}
            </CardBody>
          </Card>

          <Card>
            <CardHeader title="Workspace account" />
            <CardBody className="space-y-3 text-xs">
              <div className="flex items-center justify-between gap-3">
                <span className="text-muted">Signed in as</span>
                <span className="max-w-[60%] truncate font-medium text-ink">
                  {session.user.email}
                </span>
              </div>
              <div className="flex items-center justify-between gap-3">
                <span className="text-muted">Role</span>
                <Badge tone={session.user.role === "OWNER" ? "accent" : "neutral"}>
                  {roleLabel(session.user.role)}
                </Badge>
              </div>
              <div className="flex items-center justify-between gap-3">
                <span className="text-muted">Shop</span>
                <span className="font-medium text-ink">{session.shop.shop_name}</span>
              </div>
            </CardBody>
          </Card>

          <div className="flex items-start gap-2.5 rounded-xl border border-accent/15 bg-accent-soft/60 px-4 py-3 text-xs leading-5 text-accent-strong">
            <ShieldCheck className="mt-0.5 size-4 shrink-0" aria-hidden />
            <p>
              Money- and stock-moving actions stay pending until the owner approves them.
            </p>
          </div>

          <div className="flex items-center gap-2 px-1 text-[11px] text-muted">
            <CheckCircle2 className="size-3.5 text-positive" aria-hidden />
            Business records are never calculated in the browser.
          </div>
        </aside>
      </div>
    </div>
  );
}
