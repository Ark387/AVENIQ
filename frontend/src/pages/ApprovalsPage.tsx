import { useCallback, useEffect, useState } from "react";
import { Check, ShieldCheck, X } from "lucide-react";

import { decideApproval, listApprovals } from "../api/ai";
import { errorMessage } from "../api/client";
import type { Approval } from "../api/types";
import { useAuth } from "../auth/useAuth";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card, CardBody, CardHeader } from "../components/ui/Card";
import { ConfirmDialog } from "../components/ui/Overlay";
import { PageHeader } from "../components/ui/PageHeader";
import { EmptyState, ErrorState, PageSpinner } from "../components/ui/States";
import { useToast } from "../components/ui/Toast";
import { formatDateTime } from "../lib/format";

const FILTERS = [
  { value: "PENDING", label: "Pending" },
  { value: "APPROVED", label: "Approved" },
  { value: "REJECTED", label: "Rejected" },
];

const RESULT_TONE: Record<string, "positive" | "warning" | "danger" | "neutral"> = {
  EXECUTED: "positive",
  STALE: "warning",
  FAILED: "danger",
  EXECUTING: "neutral",
};

export default function ApprovalsPage() {
  const { session } = useAuth();
  const { notify } = useToast();
  const [status, setStatus] = useState("PENDING");
  const [items, setItems] = useState<Approval[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [decision, setDecision] = useState<"APPROVED" | "REJECTED" | null>(null);
  const [busy, setBusy] = useState(false);
  const isOwner = session?.user.role === "OWNER";

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await listApprovals(status);
      setItems(data.items);
      setSelectedId((current) =>
        current && data.items.some((item) => item.approval_id === current)
          ? current
          : data.items[0]?.approval_id ?? null,
      );
    } catch (caught) {
      setError(errorMessage(caught));
    } finally {
      setLoading(false);
    }
  }, [status]);

  useEffect(() => {
    void load();
  }, [load]);

  const selected = items.find((item) => item.approval_id === selectedId) ?? null;

  const submitDecision = async () => {
    if (!selected || !decision) return;
    setBusy(true);
    try {
      const result = await decideApproval(selected.approval_id, decision);
      notify(
        decision === "APPROVED" ? "Approval executed" : "Request rejected",
        {
          tone: decision === "APPROVED" ? "success" : "info",
          description: result.response.slice(0, 160),
        },
      );
      setDecision(null);
      await load();
    } catch (caught) {
      notify("Decision failed", { tone: "error", description: errorMessage(caught) });
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Control"
        title={isOwner ? "Approvals" : "My requests"}
        description={
          isOwner
            ? "Review and decide money- and stock-moving actions prepared by the assistant. Execution is fingerprint-checked and happens exactly once."
            : "Track the approval status of sensitive actions you have requested. Only the owner can decide."
        }
      />

      <div className="flex flex-wrap gap-2">
        {FILTERS.map((filter) => (
          <button
            key={filter.value}
            type="button"
            onClick={() => setStatus(filter.value)}
            className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors ${
              status === filter.value
                ? "border-accent/30 bg-accent-soft text-accent-strong"
                : "border-line bg-surface text-muted hover:text-ink"
            }`}
          >
            {filter.label}
          </button>
        ))}
      </div>

      {loading && <PageSpinner label="Loading approvals…" />}
      {error && (
        <Card>
          <ErrorState message={error} onRetry={load} />
        </Card>
      )}

      {!loading && !error && items.length === 0 && (
        <Card>
          <EmptyState
            icon={ShieldCheck}
            title={status === "PENDING" ? "No pending approvals" : "Nothing in this state"}
            description={
              status === "PENDING"
                ? "Sensitive assistant actions will appear here for owner review."
                : "Approvals appear here after a decision."
            }
          />
        </Card>
      )}

      {items.length > 0 && (
        <div className="grid gap-4 lg:grid-cols-[320px_1fr]">
          <div className="space-y-2">
            {items.map((approval) => (
              <button
                key={approval.approval_id}
                type="button"
                onClick={() => setSelectedId(approval.approval_id)}
                className={`w-full rounded-xl border p-3.5 text-left transition-colors ${
                  selectedId === approval.approval_id
                    ? "border-accent/40 bg-accent-soft/50"
                    : "border-line bg-surface hover:border-accent/25"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-ink">
                    #{approval.approval_id} · {approval.action_type.replaceAll("_", " ")}
                  </span>
                  <Badge
                    tone={
                      approval.result
                        ? RESULT_TONE[approval.result]
                        : approval.status === "PENDING"
                          ? "warning"
                          : approval.status === "APPROVED"
                            ? "positive"
                            : "danger"
                    }
                  >
                    {approval.result ?? approval.status}
                  </Badge>
                </div>
                <p className="mt-1.5 line-clamp-2 text-xs leading-5 text-muted">
                  {approval.summary ?? "No summary"}
                </p>
                <p className="mt-1 text-[10px] text-muted">
                  {approval.requested_by.name} · {formatDateTime(approval.requested_at)}
                </p>
              </button>
            ))}
          </div>

          {selected && (
            <Card>
              <CardHeader
                title={`Approval #${selected.approval_id}`}
                description={selected.summary ?? undefined}
                actions={
                  <>
                    <Badge tone={selected.status === "PENDING" ? "warning" : "neutral"}>
                      {selected.status}
                    </Badge>
                    {selected.result && (
                      <Badge tone={RESULT_TONE[selected.result]}>{selected.result}</Badge>
                    )}
                  </>
                }
              />
              <CardBody className="space-y-5">
                <div>
                  <p className="text-[11.5px] font-medium text-muted">
                    Proposed action
                  </p>
                  <dl className="mt-2 grid gap-2 text-sm sm:grid-cols-2">
                    <Detail label="Action" value={selected.action_type.replaceAll("_", " ")} />
                    <Detail label="Requested by" value={selected.requested_by.name} />
                    <Detail label="Requested" value={formatDateTime(selected.requested_at)} />
                    <Detail
                      label="Decided"
                      value={selected.decided_at ? formatDateTime(selected.decided_at) : "—"}
                    />
                    {selected.decision_by && (
                      <Detail label="Decided by" value={selected.decision_by.name} />
                    )}
                    {selected.run_id && (
                      <Detail label="Agent run" value={`#${selected.run_id}`} />
                    )}
                  </dl>
                </div>

                {Object.keys(selected.display).length > 0 && (
                  <div className="rounded-lg border border-line bg-panel px-4 py-3">
                    <p className="text-[11.5px] font-medium text-muted">
                      Action detail
                    </p>
                    <dl className="mt-2 grid gap-2 text-sm sm:grid-cols-2">
                      {Object.entries(selected.display).map(([key, value]) => (
                        <Detail
                          key={key}
                          label={key.replaceAll("_", " ")}
                          value={String(value ?? "—")}
                        />
                      ))}
                    </dl>
                  </div>
                )}

                {selected.status === "PENDING" && isOwner && (
                  <div className="flex flex-wrap gap-2 border-t border-line pt-4">
                    <Button
                      onClick={() => setDecision("APPROVED")}
                      leftIcon={<Check className="size-4" aria-hidden />}
                    >
                      Approve & execute
                    </Button>
                    <Button
                      variant="secondary"
                      onClick={() => setDecision("REJECTED")}
                      leftIcon={<X className="size-4" aria-hidden />}
                    >
                      Reject
                    </Button>
                    <p className="w-full text-[11px] text-muted">
                      Approval is bound to the reviewed record state. If the underlying data changed,
                      nothing is executed.
                    </p>
                  </div>
                )}

                {selected.status === "PENDING" && !isOwner && (
                  <p className="rounded-lg border border-line bg-panel px-3.5 py-2.5 text-xs text-muted">
                    Waiting for the shop owner to decide. Staff cannot approve sensitive actions.
                  </p>
                )}
              </CardBody>
            </Card>
          )}
        </div>
      )}

      <ConfirmDialog
        open={decision !== null}
        onClose={() => setDecision(null)}
        onConfirm={submitDecision}
        loading={busy}
        danger={decision === "REJECTED"}
        title={decision === "APPROVED" ? "Approve and execute?" : "Reject this request?"}
        message={
          decision === "APPROVED"
            ? "The backend will re-check the approval fingerprint and execute exactly once through the business service."
            : "No business records will be changed. The requester will see the rejection."
        }
        confirmLabel={decision === "APPROVED" ? "Approve" : "Reject"}
      />
    </div>
  );
}

function Detail({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-[11px] font-medium text-muted">{label}</dt>
      <dd className="mt-0.5 font-medium capitalize text-ink">{value}</dd>
    </div>
  );
}
