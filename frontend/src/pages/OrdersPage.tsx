import { useCallback, useState, type FormEvent } from "react";
import { Plus, Trash2 } from "lucide-react";
import { Link, useSearchParams } from "react-router-dom";

import { createOrder, listCustomers, listOrders, listProducts } from "../api/business";
import { errorMessage } from "../api/client";
import type { OrderStatus, PaymentType } from "../api/types";
import { useAuth } from "../auth/useAuth";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card, CardHeader } from "../components/ui/Card";
import { Field, Input, Select, Textarea } from "../components/ui/Field";
import { Modal } from "../components/ui/Overlay";
import { PageHeader } from "../components/ui/PageHeader";
import { EmptyState, ErrorState, PageSpinner } from "../components/ui/States";
import { useToast } from "../components/ui/Toast";
import { formatDateTime, formatMoney } from "../lib/format";
import { useApi } from "../lib/useApi";

const STATUSES: Array<OrderStatus | ""> = [
  "",
  "DRAFT",
  "PENDING_APPROVAL",
  "APPROVED",
  "COMPLETED",
  "CANCELLED",
];

const STATUS_TONE: Record<string, "neutral" | "accent" | "positive" | "warning" | "danger"> = {
  DRAFT: "neutral",
  PENDING_APPROVAL: "warning",
  APPROVED: "accent",
  COMPLETED: "positive",
  CANCELLED: "danger",
};

export default function OrdersPage() {
  const { session } = useAuth();
  const [params] = useSearchParams();
  const [status, setStatus] = useState<OrderStatus | "">("");
  const [creating, setCreating] = useState(params.get("customer") !== null);
  const load = useCallback(
    () => listOrders({ status: status || undefined, limit: 100 }),
    [status],
  );
  const orders = useApi(load);

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Transactions"
        title="Orders"
        description="Draft, approve, complete and cancel orders. Totals are always calculated by the server."
        actions={
          <Button onClick={() => setCreating(true)}>
            <Plus className="size-4" aria-hidden /> New order
          </Button>
        }
      />

      <Card>
        <CardHeader
          title="Order history"
          description={`${orders.data?.total ?? 0} orders`}
          actions={
            <Select
              value={status}
              onChange={(event) => setStatus(event.target.value as OrderStatus | "")}
              aria-label="Filter by status"
              className="w-44"
            >
              {STATUSES.map((value) => (
                <option key={value || "all"} value={value}>
                  {value ? value.replaceAll("_", " ") : "All statuses"}
                </option>
              ))}
            </Select>
          }
        />
        {orders.loading && <PageSpinner label="Loading orders…" />}
        {orders.error && (
          <ErrorState
            message={orders.error.message}
            code={orders.error.code}
            onRetry={orders.reload}
          />
        )}
        {orders.data && orders.data.items.length === 0 && (
          <EmptyState
            title="No orders"
            description="Create the first draft order for this shop."
            action={<Button onClick={() => setCreating(true)}>New order</Button>}
          />
        )}
        {orders.data && orders.data.items.length > 0 && (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-line/85 text-left text-[11px] font-medium text-muted">
                  <th className="px-5 py-2.5 font-semibold">Order</th>
                  <th className="px-3 py-2.5 font-semibold">Customer</th>
                  <th className="px-3 py-2.5 font-semibold">Payment</th>
                  <th className="px-3 py-2.5 text-right font-semibold">Total</th>
                  <th className="px-3 py-2.5 font-semibold">Status</th>
                  <th className="px-5 py-2.5 text-right font-semibold">Created</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {orders.data.items.map((order) => (
                  <tr key={order.id} className="hover:bg-panel/60">
                    <td className="px-5 py-3">
                      <Link
                        to={`/orders/${order.id}`}
                        className="font-medium text-accent hover:underline"
                      >
                        {order.order_number}
                      </Link>
                    </td>
                    <td className="px-3 py-3 text-muted">{order.customer_name ?? "Walk-in"}</td>
                    <td className="px-3 py-3 text-muted">{order.payment_type}</td>
                    <td className="px-3 py-3 text-right tabular">
                      {formatMoney(order.total, session?.shop.currency)}
                    </td>
                    <td className="px-3 py-3">
                      <Badge tone={STATUS_TONE[order.status]}>{order.status.replaceAll("_", " ")}</Badge>
                    </td>
                    <td className="px-5 py-3 text-right text-xs text-muted">
                      {formatDateTime(order.created_at)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {creating && (
        <CreateOrderModal
          initialCustomer={params.get("customer") ?? ""}
          onClose={() => setCreating(false)}
          onSaved={() => {
            setCreating(false);
            orders.reload();
          }}
        />
      )}
    </div>
  );
}

function CreateOrderModal({
  initialCustomer,
  onClose,
  onSaved,
}: {
  initialCustomer: string;
  onClose: () => void;
  onSaved: () => void;
}) {
  const { session } = useAuth();
  const { notify } = useToast();
  const loadOptions = useCallback(
    () => Promise.all([listCustomers(), listProducts({ include_inactive: false })]),
    [],
  );
  const options = useApi(loadOptions);
  const [customerId, setCustomerId] = useState(initialCustomer);
  const [paymentType, setPaymentType] = useState<PaymentType>("CASH");
  const [discount, setDiscount] = useState("0.00");
  const [notes, setNotes] = useState("");
  const [lines, setLines] = useState<Array<{ product_id: string; quantity: string }>>([
    { product_id: "", quantity: "1" },
  ]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const updateLine = (index: number, patch: Partial<{ product_id: string; quantity: string }>) => {
    setLines((current) =>
      current.map((line, position) => (position === index ? { ...line, ...patch } : line)),
    );
  };

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    const items = lines
      .filter((line) => line.product_id && Number(line.quantity) > 0)
      .map((line) => ({ product_id: Number(line.product_id), quantity: Number(line.quantity) }));
    if (items.length === 0) {
      setError("Add at least one product.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const order = await createOrder({
        customer_id: customerId ? Number(customerId) : null,
        items,
        payment_type: paymentType,
        discount,
        notes: notes.trim() || null,
        idempotency_key: crypto.randomUUID(),
      });
      notify("Draft order created", {
        tone: "success",
        description: `${order.order_number} · ${formatMoney(order.total, session?.shop.currency)}`,
      });
      onSaved();
    } catch (caught) {
      setError(errorMessage(caught));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal
      open
      onClose={onClose}
      title="Create order"
      description="Draft only: stock moves and credit entries happen after the order is completed."
      wide
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={busy}>
            Cancel
          </Button>
          <Button type="submit" form="order-form" loading={busy}>
            Create draft
          </Button>
        </>
      }
    >
      <form id="order-form" onSubmit={submit} className="space-y-4">
        {error && (
          <p className="rounded-lg border border-danger/20 bg-danger-soft px-3 py-2 text-sm text-danger">
            {error}
          </p>
        )}
        {options.loading && <PageSpinner label="Loading catalogue…" />}
        {options.error && (
          <ErrorState message={options.error.message} onRetry={options.reload} />
        )}
        {options.data && (
          <>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Customer" htmlFor="order-customer">
                <Select
                  id="order-customer"
                  value={customerId}
                  onChange={(event) => setCustomerId(event.target.value)}
                >
                  <option value="">Walk-in customer</option>
                  {options.data?.[0].map((customer) => (
                    <option key={customer.id} value={customer.id}>
                      {customer.name}
                    </option>
                  ))}
                </Select>
              </Field>
              <Field label="Payment type" htmlFor="order-payment">
                <Select
                  id="order-payment"
                  value={paymentType}
                  onChange={(event) => setPaymentType(event.target.value as PaymentType)}
                >
                  <option value="CASH">Cash</option>
                  <option value="CREDIT">Credit (Khata)</option>
                </Select>
              </Field>
            </div>

            <div className="space-y-2">
              <p className="text-xs font-medium uppercase tracking-wide text-muted">Items</p>
              {lines.map((line, index) => (
                <div key={index} className="flex gap-2">
                  <Select
                    value={line.product_id}
                    onChange={(event) => updateLine(index, { product_id: event.target.value })}
                    aria-label={`Product ${index + 1}`}
                    className="flex-1"
                  >
                    <option value="">Select product</option>
                    {options.data?.[1].map((product) => (
                      <option key={product.id} value={product.id}>
                        {product.name} · {formatMoney(product.price, session?.shop.currency)} ·{" "}
                        {product.stock_quantity} in stock
                      </option>
                    ))}
                  </Select>
                  <Input
                    type="number"
                    min="1"
                    value={line.quantity}
                    onChange={(event) => updateLine(index, { quantity: event.target.value })}
                    aria-label={`Quantity ${index + 1}`}
                    className="w-24"
                  />
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => setLines((current) => current.filter((_, i) => i !== index))}
                    disabled={lines.length === 1}
                    aria-label="Remove line"
                  >
                    <Trash2 className="size-4" aria-hidden />
                  </Button>
                </div>
              ))}
              <Button
                variant="secondary"
                size="sm"
                onClick={() => setLines((current) => [...current, { product_id: "", quantity: "1" }])}
              >
                <Plus className="size-3.5" aria-hidden /> Add item
              </Button>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Discount" htmlFor="order-discount" hint="Applied by the server.">
                <Input
                  id="order-discount"
                  type="number"
                  min="0"
                  step="0.01"
                  value={discount}
                  onChange={(event) => setDiscount(event.target.value)}
                />
              </Field>
              <Field label="Notes" htmlFor="order-notes">
                <Textarea
                  id="order-notes"
                  value={notes}
                  onChange={(event) => setNotes(event.target.value)}
                  className="min-h-10"
                />
              </Field>
            </div>
            <p className="text-[11px] text-muted">
              Line prices, discounts and the final total are computed by the backend when the order
              is created.
            </p>
          </>
        )}
      </form>
    </Modal>
  );
}
