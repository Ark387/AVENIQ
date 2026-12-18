import { useCallback, useState, type FormEvent } from "react";
import { ArrowLeft, CreditCard, Pencil } from "lucide-react";
import { Link, useParams } from "react-router-dom";

import {
  getCustomer,
  listCustomerLedger,
  listCustomerOrders,
  recordPayment,
} from "../api/business";
import { errorMessage } from "../api/client";
import type { CustomerWithBalance } from "../api/types";
import { useAuth } from "../auth/useAuth";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card, CardBody, CardHeader } from "../components/ui/Card";
import { Field, Input } from "../components/ui/Field";
import { Modal } from "../components/ui/Overlay";
import { PageHeader } from "../components/ui/PageHeader";
import { EmptyState, ErrorState, PageSpinner } from "../components/ui/States";
import { useToast } from "../components/ui/Toast";
import { formatDate, formatDateTime, formatMoney } from "../lib/format";
import { useApi } from "../lib/useApi";
import { CustomerModal } from "./CustomersPage";

export default function CustomerDetailPage() {
  const { customerId } = useParams();
  const id = Number(customerId);
  const { session } = useAuth();
  const { notify } = useToast();
  const [editing, setEditing] = useState(false);
  const [paying, setPaying] = useState(false);
  const isOwner = session?.user.role === "OWNER";

  const load = useCallback(
    () =>
      Promise.all([
        getCustomer(id),
        listCustomerLedger(id),
        listCustomerOrders(id),
      ]),
    [id],
  );
  const { data, loading, error, reload } = useApi(load);

  if (loading) return <PageSpinner label="Loading customer account…" />;
  if (error || !data) {
    return (
      <Card>
        <ErrorState
          title="Customer unavailable"
          message={error?.message ?? "Customer not found"}
          code={error?.code}
          onRetry={reload}
        />
      </Card>
    );
  }

  const [customer, ledger, orders] = data;

  return (
    <div className="space-y-6">
      <Link
        to="/customers"
        className="inline-flex items-center gap-1.5 text-xs font-medium text-muted hover:text-ink"
      >
        <ArrowLeft className="size-3.5" aria-hidden /> Customers
      </Link>
      <PageHeader
        eyebrow="Customer account"
        title={customer.name}
        description={`${customer.phone}${customer.address ? ` · ${customer.address}` : ""}`}
        actions={
          <>
            {isOwner && (
              <Button variant="secondary" onClick={() => setEditing(true)}>
                <Pencil className="size-4" aria-hidden /> Edit
              </Button>
            )}
            {isOwner && Number(customer.balance) > 0 && (
              <Button onClick={() => setPaying(true)}>
                <CreditCard className="size-4" aria-hidden /> Record payment
              </Button>
            )}
            <Link
              to={`/orders?customer=${customer.id}`}
              className="inline-flex h-10 items-center rounded-lg border border-line-strong bg-surface px-4 text-sm font-medium text-ink hover:bg-panel"
            >
              New order
            </Link>
          </>
        }
      />

      <div className="grid gap-4 sm:grid-cols-3">
        <Card>
          <CardBody>
            <p className="text-[11.5px] font-medium text-muted">
              Outstanding balance
            </p>
            <p className="mt-2 text-2xl font-semibold tabular text-ink">
              {formatMoney(customer.balance, session?.shop.currency)}
            </p>
          </CardBody>
        </Card>
        <Card>
          <CardBody>
            <p className="text-[11.5px] font-medium text-muted">
              Orders
            </p>
            <p className="mt-2 text-2xl font-semibold tabular text-ink">{customer.orders_count}</p>
          </CardBody>
        </Card>
        <Card>
          <CardBody>
            <p className="text-[11.5px] font-medium text-muted">
              Customer since
            </p>
            <p className="mt-2 text-lg font-medium text-ink">{formatDate(customer.created_at)}</p>
          </CardBody>
        </Card>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader title="Khata ledger" description="Newest entries first; balances come from the API." />
          {ledger.transactions.length === 0 ? (
            <EmptyState title="No ledger entries" description="Completed credit sales and payments appear here." />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-line/85 text-left text-[11px] font-medium text-muted">
                    <th className="px-5 py-2.5 font-semibold">Date</th>
                    <th className="px-3 py-2.5 font-semibold">Description</th>
                    <th className="px-3 py-2.5 font-semibold">Type</th>
                    <th className="px-5 py-2.5 text-right font-semibold">Amount</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {ledger.transactions.map((entry) => (
                    <tr key={entry.id}>
                      <td className="px-5 py-3 text-xs text-muted">{formatDate(entry.created_at)}</td>
                      <td className="px-3 py-3">
                        <p className="text-ink">{entry.description}</p>
                        <p className="text-[11px] text-muted">{entry.source}</p>
                      </td>
                      <td className="px-3 py-3">
                        <Badge tone={entry.entry_type === "DEBIT" ? "warning" : "positive"}>
                          {entry.entry_type}
                        </Badge>
                      </td>
                      <td className="px-5 py-3 text-right tabular">
                        {formatMoney(entry.amount, session?.shop.currency)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>

        <Card>
          <CardHeader title="Recent orders" />
          {orders.items.length === 0 ? (
            <EmptyState title="No orders" description="Create an order for this customer from the Orders workspace." />
          ) : (
            <CardBody className="space-y-3">
              {orders.items.slice(0, 8).map((order) => (
                <Link
                  key={order.id}
                  to={`/orders/${order.id}`}
                  className="flex items-center justify-between gap-3 rounded-lg border border-line px-3.5 py-2.5 hover:border-accent/40"
                >
                  <div>
                    <p className="text-sm font-medium text-ink">{order.order_number}</p>
                    <p className="text-[11px] text-muted">{formatDateTime(order.created_at)}</p>
                  </div>
                  <div className="text-right">
                    <p className="text-sm font-medium tabular">
                      {formatMoney(order.total, session?.shop.currency)}
                    </p>
                    <p className="text-[11px] text-muted">{order.status.replaceAll("_", " ")}</p>
                  </div>
                </Link>
              ))}
            </CardBody>
          )}
        </Card>
      </div>

      {editing && (
        <CustomerModal
          customer={customer}
          onClose={() => setEditing(false)}
          onSaved={() => {
            setEditing(false);
            reload();
            notify("Customer updated", { tone: "success" });
          }}
        />
      )}

      {paying && (
        <PaymentModal
          customer={customer}
          onClose={() => setPaying(false)}
          onSaved={() => {
            setPaying(false);
            reload();
            notify("Payment recorded", { tone: "success", description: customer.name });
          }}
        />
      )}
    </div>
  );
}

function PaymentModal({
  customer,
  onClose,
  onSaved,
}: {
  customer: CustomerWithBalance;
  onClose: () => void;
  onSaved: () => void;
}) {
  const [amount, setAmount] = useState(customer.balance);
  const [reference, setReference] = useState("");
  const [description, setDescription] = useState("Khata payment");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await recordPayment({
        customer_id: customer.id,
        amount,
        reference: reference.trim() || null,
        description: description.trim() || null,
        idempotency_key: crypto.randomUUID(),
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
      title={`Record payment · ${customer.name}`}
      description="This posts a CREDIT entry to the append-only ledger through the existing Khata service."
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={busy}>
            Cancel
          </Button>
          <Button type="submit" form="payment-form" loading={busy}>
            Record payment
          </Button>
        </>
      }
    >
      <form id="payment-form" onSubmit={submit} className="space-y-4">
        {error && (
          <p className="rounded-lg border border-danger/20 bg-danger-soft px-3 py-2 text-sm text-danger">
            {error}
          </p>
        )}
        <Field label="Amount" htmlFor="payment-amount" hint={`Outstanding: ${customer.balance}`}>
          <Input
            id="payment-amount"
            type="number"
            min="0.01"
            step="0.01"
            value={amount}
            onChange={(event) => setAmount(event.target.value)}
            required
          />
        </Field>
        <Field label="Reference" htmlFor="payment-reference">
          <Input
            id="payment-reference"
            value={reference}
            onChange={(event) => setReference(event.target.value)}
            placeholder="Receipt or transfer reference"
          />
        </Field>
        <Field label="Description" htmlFor="payment-description">
          <Input
            id="payment-description"
            value={description}
            onChange={(event) => setDescription(event.target.value)}
          />
        </Field>
      </form>
    </Modal>
  );
}
