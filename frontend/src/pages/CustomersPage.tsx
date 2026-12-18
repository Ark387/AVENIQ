import { useCallback, useState, type FormEvent } from "react";
import { Pencil, Plus, Search } from "lucide-react";
import { Link } from "react-router-dom";

import { createCustomer, listCustomers, updateCustomer } from "../api/business";
import { errorMessage } from "../api/client";
import type { CustomerWithBalance } from "../api/types";
import { useAuth } from "../auth/useAuth";
import { Button } from "../components/ui/Button";
import { Card, CardBody, CardHeader } from "../components/ui/Card";
import { Field, Input, Textarea } from "../components/ui/Field";
import { Modal } from "../components/ui/Overlay";
import { PageHeader } from "../components/ui/PageHeader";
import { EmptyState, ErrorState, PageSpinner } from "../components/ui/States";
import { useToast } from "../components/ui/Toast";
import { formatMoney } from "../lib/format";
import { useApi } from "../lib/useApi";

export default function CustomersPage() {
  const { session } = useAuth();
  const [query, setQuery] = useState("");
  const [editing, setEditing] = useState<CustomerWithBalance | null | undefined>(undefined);
  const load = useCallback(() => listCustomers(query || undefined), [query]);
  const customers = useApi(load);
  const canManage = session?.user.role === "OWNER";

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Catalogue"
        title="Customers"
        description="Directory with live Khata balances. Balances are calculated by the ledger service."
        actions={
          canManage ? (
            <Button onClick={() => setEditing(null)}>
              <Plus className="size-4" aria-hidden /> Add customer
            </Button>
          ) : undefined
        }
      />

      <Card>
        <CardHeader
          title="Customer directory"
          description={`${customers.data?.length ?? 0} customers`}
        />
        <CardBody className="border-b border-line py-3">
          <div className="relative">
            <Search
              className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted"
              aria-hidden
            />
            <Input
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Search name or phone"
              className="pl-9"
              aria-label="Search customers"
            />
          </div>
        </CardBody>
        {customers.loading && <PageSpinner label="Loading customers…" />}
        {customers.error && (
          <ErrorState
            message={customers.error.message}
            code={customers.error.code}
            onRetry={customers.reload}
          />
        )}
        {customers.data && customers.data.length === 0 && (
          <EmptyState title="No customers found" description="Adjust the search or add a customer." />
        )}
        {customers.data && customers.data.length > 0 && (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-line/85 text-left text-[11px] font-medium text-muted">
                  <th className="px-5 py-2.5 font-semibold">Customer</th>
                  <th className="px-3 py-2.5 font-semibold">Phone</th>
                  <th className="px-3 py-2.5 text-right font-semibold">Orders</th>
                  <th className="px-3 py-2.5 text-right font-semibold">Balance</th>
                  <th className="px-5 py-2.5 text-right font-semibold">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {customers.data.map((customer) => (
                  <tr key={customer.id} className="hover:bg-panel/60">
                    <td className="px-5 py-3">
                      <Link
                        to={`/customers/${customer.id}`}
                        className="font-medium text-accent hover:underline"
                      >
                        {customer.name}
                      </Link>
                      {customer.address && (
                        <p className="max-w-xs truncate text-[11px] text-muted">
                          {customer.address}
                        </p>
                      )}
                    </td>
                    <td className="px-3 py-3 text-muted">{customer.phone}</td>
                    <td className="px-3 py-3 text-right tabular">{customer.orders_count}</td>
                    <td className="px-3 py-3 text-right tabular">
                      <span
                        className={
                          Number(customer.balance) > 0 ? "font-medium text-warning" : "text-muted"
                        }
                      >
                        {formatMoney(customer.balance, session?.shop.currency)}
                      </span>
                    </td>
                    <td className="px-5 py-3 text-right">
                      <div className="flex justify-end gap-1">
                        <Link
                          to={`/customers/${customer.id}`}
                          className="rounded-md px-2 py-1 text-xs font-medium text-accent hover:bg-accent-soft"
                        >
                          View
                        </Link>
                        {canManage && (
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => setEditing(customer)}
                            aria-label={`Edit ${customer.name}`}
                          >
                            <Pencil className="size-3.5" aria-hidden />
                          </Button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {editing !== undefined && (
        <CustomerModal
          customer={editing}
          onClose={() => setEditing(undefined)}
          onSaved={() => {
            setEditing(undefined);
            customers.reload();
          }}
        />
      )}
    </div>
  );
}

export function CustomerModal({
  customer,
  onClose,
  onSaved,
}: {
  customer: CustomerWithBalance | null;
  onClose: () => void;
  onSaved: () => void;
}) {
  const { notify } = useToast();
  const [name, setName] = useState(customer?.name ?? "");
  const [phone, setPhone] = useState(customer?.phone ?? "");
  const [address, setAddress] = useState(customer?.address ?? "");
  const [notes, setNotes] = useState(customer?.notes ?? "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    const payload = {
      name: name.trim(),
      phone: phone.trim(),
      address: address.trim() || null,
      notes: notes.trim() || null,
    };
    try {
      if (customer) {
        await updateCustomer(customer.id, payload);
        notify("Customer updated", { tone: "success", description: name });
      } else {
        await createCustomer(payload);
        notify("Customer created", { tone: "success", description: name });
      }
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
      title={customer ? `Edit ${customer.name}` : "Add customer"}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={busy}>
            Cancel
          </Button>
          <Button type="submit" form="customer-form" loading={busy}>
            {customer ? "Save changes" : "Create customer"}
          </Button>
        </>
      }
    >
      <form id="customer-form" onSubmit={submit} className="space-y-4">
        {error && (
          <p className="rounded-lg border border-danger/20 bg-danger-soft px-3 py-2 text-sm text-danger">
            {error}
          </p>
        )}
        <Field label="Name" htmlFor="customer-name">
          <Input
            id="customer-name"
            value={name}
            onChange={(event) => setName(event.target.value)}
            required
          />
        </Field>
        <Field label="Phone" htmlFor="customer-phone">
          <Input
            id="customer-phone"
            value={phone}
            onChange={(event) => setPhone(event.target.value)}
            required
          />
        </Field>
        <Field label="Address" htmlFor="customer-address">
          <Input
            id="customer-address"
            value={address}
            onChange={(event) => setAddress(event.target.value)}
          />
        </Field>
        <Field label="Notes" htmlFor="customer-notes">
          <Textarea
            id="customer-notes"
            value={notes}
            onChange={(event) => setNotes(event.target.value)}
          />
        </Field>
      </form>
    </Modal>
  );
}
