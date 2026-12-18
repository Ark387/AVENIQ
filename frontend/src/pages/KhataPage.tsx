import { useCallback } from "react";
import { CreditCard, Users, Wallet } from "lucide-react";
import { Link } from "react-router-dom";

import { getKhataSummary } from "../api/business";
import { useAuth } from "../auth/useAuth";
import { Card, CardBody, CardHeader } from "../components/ui/Card";
import { PageHeader } from "../components/ui/PageHeader";
import { EmptyState, ErrorState, PageSpinner } from "../components/ui/States";
import { formatMoney } from "../lib/format";
import { useApi } from "../lib/useApi";

export default function KhataPage() {
  const { session } = useAuth();
  const load = useCallback(() => getKhataSummary(), []);
  const { data, loading, error, reload } = useApi(load);
  const currency = session?.shop.currency;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Transactions"
        title="Khata"
        description="Outstanding customer credit and today's recorded payments. Every figure is calculated by the ledger service."
      />

      {loading && <PageSpinner label="Loading Khata summary…" />}
      {error && (
        <Card>
          <ErrorState message={error.message} code={error.code} onRetry={reload} />
        </Card>
      )}

      {data && (
        <>
          <div className="grid gap-4 sm:grid-cols-3">
            <Card>
              <CardBody>
                <div className="flex items-start justify-between">
                  <p className="text-[11.5px] font-medium text-muted">
                    Outstanding credit
                  </p>
                  <Wallet className="size-4 text-accent" aria-hidden />
                </div>
                <p className="mt-3 text-2xl font-semibold tabular text-ink">
                  {formatMoney(data.outstanding_total, currency)}
                </p>
              </CardBody>
            </Card>
            <Card>
              <CardBody>
                <div className="flex items-start justify-between">
                  <p className="text-[11.5px] font-medium text-muted">
                    Payments today
                  </p>
                  <CreditCard className="size-4 text-accent" aria-hidden />
                </div>
                <p className="mt-3 text-2xl font-semibold tabular text-ink">
                  {formatMoney(data.payments_today, currency)}
                </p>
              </CardBody>
            </Card>
            <Card>
              <CardBody>
                <div className="flex items-start justify-between">
                  <p className="text-[11.5px] font-medium text-muted">
                    Customers with balance
                  </p>
                  <Users className="size-4 text-accent" aria-hidden />
                </div>
                <p className="mt-3 text-2xl font-semibold tabular text-ink">
                  {data.customers_with_balance}
                </p>
              </CardBody>
            </Card>
          </div>

          <Card>
            <CardHeader
              title="Outstanding balances"
              description="Open the customer account to review the ledger and record an owner payment."
            />
            {data.customers.length === 0 ? (
              <EmptyState
                title="No outstanding credit"
                description="Every customer account is settled."
              />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-line/85 text-left text-[11px] font-medium text-muted">
                      <th className="px-5 py-2.5 font-semibold">Customer</th>
                      <th className="px-3 py-2.5 font-semibold">Phone</th>
                      <th className="px-3 py-2.5 text-right font-semibold">Balance</th>
                      <th className="px-5 py-2.5 text-right font-semibold">Account</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line">
                    {data.customers.map((row) => (
                      <tr key={row.customer_id} className="hover:bg-panel/60">
                        <td className="px-5 py-3 font-medium text-ink">{row.customer_name}</td>
                        <td className="px-3 py-3 text-muted">{row.phone}</td>
                        <td className="px-3 py-3 text-right font-medium tabular text-warning">
                          {formatMoney(row.balance, currency)}
                        </td>
                        <td className="px-5 py-3 text-right">
                          <Link
                            to={`/customers/${row.customer_id}`}
                            className="text-xs font-medium text-accent hover:underline"
                          >
                            View ledger
                          </Link>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </>
      )}
    </div>
  );
}
