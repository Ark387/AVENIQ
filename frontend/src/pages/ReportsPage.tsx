import { useCallback } from "react";

import { getDailyReport, getInventoryReport, getSalesReport } from "../api/business";
import { useAuth } from "../auth/useAuth";
import { Badge } from "../components/ui/Badge";
import { Card, CardBody, CardHeader } from "../components/ui/Card";
import { PageHeader } from "../components/ui/PageHeader";
import { ErrorState, PageSpinner } from "../components/ui/States";
import { formatDate, formatMoney } from "../lib/format";
import { useApi } from "../lib/useApi";

export default function ReportsPage() {
  const { session } = useAuth();
  const load = useCallback(
    () => Promise.all([getDailyReport(), getSalesReport(30), getInventoryReport()]),
    [],
  );
  const { data, loading, error, reload } = useApi(load);

  if (loading) return <PageSpinner label="Building reports…" />;
  if (error || !data) {
    return (
      <Card>
        <ErrorState message={error?.message ?? "Reports unavailable"} code={error?.code} onRetry={reload} />
      </Card>
    );
  }

  const [daily, sales, inventory] = data;
  const currency = session?.shop.currency ?? daily.currency;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Intelligence"
        title="Reports"
        description="Database-derived daily, sales and inventory reporting. No figures are recomputed in the browser."
      />

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Metric label={`Sales · ${formatDate(daily.date)}`} value={formatMoney(daily.sales_total, currency)} />
        <Metric label="Orders completed" value={String(daily.orders_completed)} />
        <Metric label="Payments received" value={formatMoney(daily.payments_received, currency)} />
        <Metric label="Outstanding credit" value={formatMoney(daily.outstanding_credit, currency)} />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader title="Sales report" description={`Last ${sales.days} days`} />
          <CardBody className="space-y-3 text-sm">
            <Row label="Total sales" value={formatMoney(sales.total_sales, currency)} />
            <Row label="Total orders" value={String(sales.total_orders)} />
            <div className="border-t border-line pt-3">
              <p className="mb-2 text-[11px] font-medium text-muted">Top products</p>
              {sales.top_products.map((product) => (
                <div key={product.product_id} className="flex justify-between gap-3 py-1.5">
                  <span className="text-ink">{product.product_name}</span>
                  <span className="tabular text-muted">
                    {product.quantity_sold} · {formatMoney(product.revenue, currency)}
                  </span>
                </div>
              ))}
            </div>
          </CardBody>
        </Card>

        <Card>
          <CardHeader
            title="Inventory report"
            description="Valuation and stock health"
            actions={<Badge tone="accent">{inventory.rows.length} products</Badge>}
          />
          <CardBody className="space-y-3 text-sm">
            <Row label="Inventory value" value={formatMoney(inventory.inventory_value, currency)} />
            <Row label="Low stock" value={String(inventory.low_stock_count)} />
            <Row label="Out of stock" value={String(inventory.out_of_stock_count)} />
            <Row label="Average order value" value={formatMoney(daily.average_order_value, currency)} />
            <Row label="New credit issued" value={formatMoney(daily.new_credit_issued, currency)} />
          </CardBody>
        </Card>
      </div>
    </div>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <Card>
      <CardBody>
        <p className="text-[11.5px] font-medium text-muted">{label}</p>
        <p className="mt-2 text-xl font-semibold tabular text-ink">{value}</p>
      </CardBody>
    </Card>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between gap-3">
      <span className="text-muted">{label}</span>
      <span className="font-medium tabular text-ink">{value}</span>
    </div>
  );
}
