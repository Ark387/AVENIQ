import { useCallback } from "react";

import { getLlmStatus, getSafeSettings } from "../api/system";
import { useAuth } from "../auth/useAuth";
import { Badge } from "../components/ui/Badge";
import { Card, CardBody, CardHeader } from "../components/ui/Card";
import { PageHeader } from "../components/ui/PageHeader";
import { ErrorState, PageSpinner } from "../components/ui/States";
import { roleLabel } from "../lib/format";
import { useApi } from "../lib/useApi";

export default function SettingsPage() {
  const { session } = useAuth();
  const loadLlm = useCallback(() => getLlmStatus(), []);
  const loadSettings = useCallback(() => getSafeSettings(), []);
  const llm = useApi(loadLlm);
  const settings = useApi(loadSettings);

  if (!session) return null;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Owner settings"
        title="Workspace settings"
        description="Shop profile, account details and the configured AI provider plan. Credentials are never exposed to the browser."
      />

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader title="Shop profile" description="Identity used across every record." />
          <CardBody className="space-y-3 text-sm">
            <Row label="Shop name" value={session.shop.shop_name} />
            <Row label="Currency" value={session.shop.currency} />
            <Row label="Owner account" value={`#${session.shop.owner_id ?? session.user.id}`} />
          </CardBody>
        </Card>

        <Card>
          <CardHeader title="Your account" description="Authenticated session details." />
          <CardBody className="space-y-3 text-sm">
            <Row label="Name" value={session.user.name} />
            <Row label="Email" value={session.user.email} />
            <Row label="Role" value={roleLabel(session.user.role)} />
          </CardBody>
        </Card>
      </div>

      <Card>
        <CardHeader
          title="AI providers"
          description="Provider ordering and availability reported by the backend gateway."
          actions={
            llm.data && (
              <Badge tone={llm.data.effective_mode === "mock" ? "neutral" : "accent"}>
                {llm.data.effective_mode}
              </Badge>
            )
          }
        />
        <CardBody>
          {llm.loading && <PageSpinner label="Reading provider status…" />}
          {llm.error && (
            <ErrorState
              title="Provider status unavailable"
              message={llm.error.message}
              code={llm.error.code}
              onRetry={llm.reload}
            />
          )}
          {llm.data && (
            <div className="divide-y divide-line">
              {llm.data.providers.map((provider) => (
                <div
                  key={provider.name}
                  className="flex flex-wrap items-center justify-between gap-3 py-3 first:pt-0 last:pb-0"
                >
                  <div>
                    <p className="text-sm font-medium capitalize text-ink">{provider.name}</p>
                    <p className="mt-0.5 text-xs text-muted">
                      {provider.model} · {provider.role}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge tone={provider.configured ? "positive" : "neutral"}>
                      {provider.configured ? "Configured" : "No key"}
                    </Badge>
                    <Badge tone={provider.available ? "positive" : "warning"}>
                      {provider.available ? "Available" : "Unavailable"}
                    </Badge>
                  </div>
                </div>
              ))}
              {llm.data.providers.length === 0 && (
                <p className="py-2 text-sm text-muted">No providers reported.</p>
              )}
            </div>
          )}
        </CardBody>
      </Card>

      <Card>
        <CardHeader title="Runtime" description="Read-only values from the backend configuration." />
        <CardBody className="grid gap-3 text-sm sm:grid-cols-3">
          <div className="rounded-lg border border-line bg-panel px-3.5 py-3">
            <p className="text-[11.5px] font-medium text-muted">
              Currency
            </p>
            <p className="mt-1 font-medium text-ink">{settings.data?.currency ?? "—"}</p>
          </div>
          <div className="rounded-lg border border-line bg-panel px-3.5 py-3">
            <p className="text-[11.5px] font-medium text-muted">
              LLM mode
            </p>
            <p className="mt-1 font-medium capitalize text-ink">
              {settings.data?.llm_mode ?? "—"}
            </p>
          </div>
          <div className="rounded-lg border border-line bg-panel px-3.5 py-3">
            <p className="text-[11.5px] font-medium text-muted">
              Request timeout
            </p>
            <p className="mt-1 font-medium text-ink">
              {settings.data ? `${settings.data.llm_timeout_seconds}s` : "—"}
            </p>
          </div>
        </CardBody>
      </Card>
    </div>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between gap-3">
      <span className="text-xs text-muted">{label}</span>
      <span className="max-w-[65%] truncate text-right font-medium text-ink">{value}</span>
    </div>
  );
}
