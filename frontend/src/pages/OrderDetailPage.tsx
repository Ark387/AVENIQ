import { useCallback, useState } from "react";
import { ArrowLeft } from "lucide-react";
import { Link, useParams } from "react-router-dom";

import { getOrder, orderAction } from "../api/business";
import { errorMessage } from "../api/client";
import { useAuth } from "../auth/useAuth";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card, CardBody, CardHeader } from "../components/ui/Card";
import { ConfirmDialog } from "../components/ui/Overlay";
import { PageHeader } from "../components/ui/PageHeader";
import { ErrorState, PageSpinner } from "../components/ui/States";
import { useToast } from "../components/ui/Toast";
import { formatDateTime, formatMoney } from "../lib/format";
import { useApi } from "../lib/useApi";

type Action = "submit" | "approve" | "complete" | "cancel";

const STATUS_TONE: Record<string, "neutral" | "accent" | "positive" | "warning" | "danger"> = {
  DRAFT: "neutral",
  PENDING_APPROVAL: "warning",
  APPROVED: "accent",
  COMPLETED: "positive",
  CANCELLED: "danger",
};

export default function OrderDetailPage() {
  const { orderId } = useParams();
  const id = Number(orderId);
  const { session } = useAuth();
  const { notify } = useToast();
  const load = useCallback(() => getOrder(id), [id]);
  const { data: order, loading, error, reload } = useApi(load);
  const [pending, setPending] = useState<Action | null>(null);
  const [busy, setBusy] = useState(false);

  if (loading) return <PageSpinner label="Loading order…" />;
  if (error || !order) {
    return (
      <Card>
        <ErrorState
          title="Order unavailable"
          message={error?.message ?? "Order not found"}
          code={error?.code}
          onRetry={reload}
        />
      </Card>
    );
  }

  const isOwner = session?.user.role === "OWNER";

  const available: Array<{ action: Action; label: string; ownerOnly: boolean; danger?: boolean }> = [];
  if (order.status === "DRAFT") available.push({ action: "submit", label: "Submit for approval", ownerOnly: false });
  if (order.status === "PENDING_APPROVAL" && isOwner)
    available.push({ action: "approve", label: "Approve order", ownerOnly: true });
  if (order.status === "APPROVED" && isOwner)
    available.push({ action: "complete", label: "Complete order", ownerOnly: true });
  if (order.status === "COMPLETED" && isOwner)
    available.push({ action: "cancel", label: "Cancel order", ownerOnly: true, danger: true });

  const runAction = async () => {
    if (!pending) return;
    setBusy(true);
    try {
      const updated = await orderAction(order.id, pending);
      notify("Order updated", {
        tone: "success",
        description: `${updated.order_number} is now ${updated.status.replaceAll("_", " ")}`,
      });
      setPending(null);
      reload();
    } catch (caught) {
      notify("Order action failed", { tone: "error", description: errorMessage(caught) });
    } finally {
      setBusy(false);
    }
  };

  const actionLabels: Record<Action, string> = {
    submit: "submit this order for approval",
    approve: "approve this order",
    complete: "complete this order and deduct stock",
    cancel: "cancel this completed order and restore stock",
  };

  return (
    <div className="space-y-6">
      <Link
        to="/orders"
        className="inline-flex items-center gap-1.5 text-xs font-medium text-muted hover:text-ink"
      >
        <ArrowLeft className="size-3.5" aria-hidden /> Orders
      </Link>
      <PageHeader
        eyebrow="Order detail"
        title={order.order_number}
        description={`${order.customer_name ?? "Walk-in customer"} · ${formatDateTime(order.created_at)}`}
        actions={
          <>
            <Badge tone={STATUS_TONE[order.status]}>{order.status.replaceAll("_", " ")}</Badge>
            {available.map((item) => (
              <Button
                key={item.action}
                variant={item.danger ? "danger" : item.action === "submit" ? "secondary" : "primary"}
                onClick={() => setPending(item.action)}
              >
                {item.label}
              </Button>
            ))}
          </>
        }
      />

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader title="Items" />
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-line/85 text-left text-[11px] font-medium text-muted">
                  <th className="px-5 py-2.5 font-semibold">Product</th>
                  <th className="px-3 py-2.5 text-right font-semibold">Qty</th>
                  <th className="px-3 py-2.5 text-right font-semibold">Unit price</th>
                  <th className="px-5 py-2.5 text-right font-semibold">Line total</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {order.items.map((item) => (
                  <tr key={item.id}>
                    <td className="px-5 py-3 font-medium text-ink">{item.product_name}</td>
                    <td className="px-3 py-3 text-right tabular">{item.quantity}</td>
                    <td className="px-3 py-3 text-right tabular">
                      {formatMoney(item.unit_price, session?.shop.currency)}
                    </td>
                    <td className="px-5 py-3 text-right tabular">
                      {formatMoney(item.line_total, session?.shop.currency)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <CardBody className="border-t border-line">
            <dl className="ml-auto max-w-xs space-y-2 text-sm">
              <div className="flex justify-between gap-4">
                <dt className="text-muted">Subtotal</dt>
                <dd className="tabular">{formatMoney(order.subtotal, session?.shop.currency)}</dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt className="text-muted">Discount</dt>
                <dd className="tabular">{formatMoney(order.discount, session?.shop.currency)}</dd>
              </div>
              <div className="flex justify-between gap-4 border-t border-line pt-2 font-semibold">
                <dt>Total</dt>
                <dd className="tabular">{formatMoney(order.total, session?.shop.currency)}</dd>
              </div>
            </dl>
          </CardBody>
        </Card>

        <Card>
          <CardHeader title="Lifecycle" description="Server-recorded state and actor timestamps." />
          <CardBody className="space-y-3 text-xs">
            <Row label="Payment" value={order.payment_type} />
            <Row label="Created" value={formatDateTime(order.created_at)} />
            <Row label="Approved" value={formatDateTime(order.approved_at)} />
            <Row label="Completed" value={formatDateTime(order.completed_at)} />
            <Row label="Cancelled" value={formatDateTime(order.cancelled_at)} />
            {order.notes && (
              <div className="border-t border-line pt-3">
                <p className="text-muted">Notes</p>
                <p className="mt-1 whitespace-pre-wrap text-ink">{order.notes}</p>
              </div>
            )}
          </CardBody>
        </Card>
      </div>

      <ConfirmDialog
        open={pending !== null}
        onClose={() => setPending(null)}
        onConfirm={runAction}
        loading={busy}
        danger={pending === "cancel"}
        title="Confirm order action"
        message={`You are about to ${pending ? actionLabels[pending] : "update this order"}. This will be checked against the current order state by the backend.`}
        confirmLabel="Confirm"
      />
    </div>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between gap-3">
      <span className="text-muted">{label}</span>
      <span className="text-right font-medium text-ink">{value}</span>
    </div>
  );
}
