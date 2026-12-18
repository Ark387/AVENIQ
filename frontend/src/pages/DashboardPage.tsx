import { useCallback } from "react";
import { AlertTriangle, ArrowRight, CreditCard, Package, ShoppingCart, TrendingUp } from "lucide-react";
import { Link } from "react-router-dom";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import {
  getDashboardAlerts,
  getDashboardSummary,
  getSalesTrend,
  getTopProducts,
} from "../api/business";
import { Badge, StatusDot } from "../components/ui/Badge";
import { Card, CardBody, CardHeader } from "../components/ui/Card";
import { ErrorState, PageSpinner, Skeleton } from "../components/ui/States";
import { formatDateTime, formatMoney, formatNumber } from "../lib/format";
import { useApi } from "../lib/useApi";

type Tone = "neutral" | "accent" | "positive" | "warning" | "danger";

const STATUS_TONE: Record<string, Tone> = {
  DRAFT: "neutral",
  PENDING_APPROVAL: "warning",
  APPROVED: "accent",
  COMPLETED: "positive",
  CANCELLED: "danger",
};

const statusLabel = (status: string) =>
  status.replace(/_/g, " ").toLowerCase();

function Kpi({
  label,
  value,
  hint,
  icon: Icon,
  money = false,
}: {
  label: string;
  value: string;
  hint: string;
  icon: typeof TrendingUp;
  money?: boolean;
}) {
  return (
    <div className="relative px-5 py-[18px] sm:px-6">
      <div className="flex items-start justify-between gap-3">
        <p className="text-[12px] font-medium text-muted">{label}</p>
        <span className="flex size-7 items-center justify-center rounded-[7px] bg-panel text-muted ring-1 ring-inset ring-line">
          <Icon className="size-[14px]" aria-hidden />
        </span>
      </div>
      <p
        className={
          money
            ? "mt-2.5 font-display text-[26px] font-semibold leading-none tracking-[-0.03em] text-brass tabular"
            : "mt-2.5 font-display text-[26px] font-semibold leading-none tracking-[-0.03em] text-ink tabular"
        }
      >
        {value}
      </p>
      <p className="mt-2 text-[11.5px] leading-5 text-muted">{hint}</p>
    </div>
  );
}

export default function DashboardPage() {
  const load = useCallback(
    () =>
      Promise.all([
        getDashboardSummary(),
        getSalesTrend(7),
        getTopProducts(5),
        getDashboardAlerts(),
      ]),
    [],
  );
  const { data, loading, error, reload } = useApi(load);

  if (error) {
    return (
      <Card>
        <ErrorState
          title="Dashboard unavailable"
          message={error.message}
          code={error.code}
          onRetry={reload}
        />
      </Card>
    );
  }
  if (loading || !data) {
    return (
      <div className="space-y-4">
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {[0, 1, 2, 3].map((key) => (
            <Skeleton key={key} className="h-[118px]" />
          ))}
        </div>
        <PageSpinner label="Loading business metrics…" />
      </div>
    );
  }

  const [summary, trend, top, alerts] = data;
  const chart = trend.map((point) => ({
    day: point.date.slice(5),
    sales: Number(point.sales),
    orders: point.orders,
  }));

  return (
    <div className="animate-rise space-y-4">
      <Card className="overflow-hidden">
        <div className="grid divide-y divide-line sm:grid-cols-2 sm:divide-y-0 xl:grid-cols-4 xl:divide-x">
          <div className="sm:border-b sm:border-line xl:border-b-0">
            <Kpi
              label="Today's sales"
              value={formatMoney(summary.today_sales, summary.currency)}
              hint={`${summary.today_orders} orders completed`}
              icon={TrendingUp}
            />
          </div>
          <div className="border-line sm:border-b xl:border-b-0">
            <Kpi
              label="Outstanding Khata"
              value={formatMoney(summary.outstanding_credit, summary.currency)}
              hint="Customer credit across the shop"
              icon={CreditCard}
              money
            />
          </div>
          <div className="border-line sm:border-b xl:border-b-0">
            <Kpi
              label="Low stock"
              value={formatNumber(summary.low_stock_count)}
              hint={`${alerts.out_of_stock.length} out of stock`}
              icon={Package}
            />
          </div>
          <Kpi
            label="Pending orders"
            value={formatNumber(summary.pending_approvals)}
            hint="Awaiting owner approval"
            icon={ShoppingCart}
          />
        </div>
      </Card>

      <div className="grid items-start gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader
            title="Sales trend"
            description="Completed sales over the last 7 days."
            actions={
              <span className="text-[11px] font-medium text-muted">Last 7 days</span>
            }
          />
          <CardBody className="pt-5">
            {chart.every((point) => point.sales === 0) ? (
              <div className="flex h-[248px] flex-col items-center justify-center rounded-[10px] border border-dashed border-line bg-panel/40 text-center">
                <p className="text-[13px] font-medium text-ink">No completed sales in this window</p>
                <p className="mt-1 max-w-xs text-[12px] leading-5 text-muted">
                  Complete an order and the seven-day trend appears here.
                </p>
              </div>
            ) : (
            <div className="h-[248px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={chart} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
                  <defs>
                    <linearGradient id="salesFill" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#0b6b5f" stopOpacity={0.2} />
                      <stop offset="70%" stopColor="#0b6b5f" stopOpacity={0.03} />
                      <stop offset="100%" stopColor="#0b6b5f" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="2 4" stroke="#e3e5dd" vertical={false} />
                  <XAxis
                    dataKey="day"
                    tickLine={false}
                    axisLine={false}
                    tick={{ fontSize: 11, fill: "#65756e" }}
                    dy={6}
                  />
                  <YAxis
                    tickLine={false}
                    axisLine={false}
                    tick={{ fontSize: 11, fill: "#65756e" }}
                    width={52}
                  />
                  <Tooltip
                    cursor={{ stroke: "#cbd1c5", strokeDasharray: "3 3" }}
                    formatter={(value) => formatMoney(Number(value ?? 0), summary.currency)}
                    contentStyle={{
                      borderRadius: 10,
                      border: "1px solid #e3e5dd",
                      fontSize: 12,
                      boxShadow: "0 12px 28px -16px rgb(22 33 29 / 0.3)",
                    }}
                  />
                  <Area
                    type="monotone"
                    dataKey="sales"
                    stroke="#0b6b5f"
                    strokeWidth={1.75}
                    fill="url(#salesFill)"
                    activeDot={{ r: 3.5, strokeWidth: 2, stroke: "#ffffff" }}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
            )}
          </CardBody>
        </Card>

        <Card>
          <CardHeader
            title="Top products"
            description="By revenue."
            actions={
              <Link
                to="/reports"
                className="text-[12px] font-medium text-accent hover:text-accent-strong"
              >
                Reports
              </Link>
            }
          />
          <CardBody className="divide-y divide-line/80 px-0 py-0">
            {top.length === 0 && (
              <p className="px-5 py-6 text-[13px] text-muted">No completed sales yet.</p>
            )}
            {top.map((row) => (
              <div
                key={row.product_id}
                className="flex items-center justify-between gap-3 px-5 py-3 first:pt-3.5"
              >
                <div className="min-w-0">
                  <p className="truncate text-[13px] font-medium text-ink">{row.product_name}</p>
                  <p className="mt-0.5 text-[11.5px] text-muted">{row.quantity_sold} sold</p>
                </div>
                <p className="shrink-0 font-display text-[13px] font-medium text-ink tabular">
                  {formatMoney(row.revenue, summary.currency)}
                </p>
              </div>
            ))}
          </CardBody>
        </Card>
      </div>

      <div className="grid items-start gap-4 lg:grid-cols-3">
        <Card className="min-w-0 lg:col-span-2">
          <CardHeader
            title="Recent orders"
            description="Latest activity from the order ledger."
            actions={
              <Link
                to="/orders"
                className="inline-flex items-center gap-1 text-[12px] font-medium text-accent hover:text-accent-strong"
              >
                All orders <ArrowRight className="size-3" aria-hidden />
              </Link>
            }
          />
          <CardBody className="p-0">
            <div className="overflow-x-auto">
              <table className="w-full text-[13px]">
                <thead>
                  <tr className="border-b border-line text-left text-[11px] font-medium text-muted">
                    <th className="px-5 py-2.5 font-medium">Order</th>
                    <th className="px-3 py-2.5 font-medium">Customer</th>
                    <th className="px-3 py-2.5 text-right font-medium">Total</th>
                    <th className="px-3 py-2.5 font-medium">Status</th>
                    <th className="px-5 py-2.5 text-right font-medium">Created</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line/70">
                  {summary.recent_orders.map((order) => (
                    <tr key={order.id} className="group transition-colors hover:bg-panel/70">
                      <td className="px-5 py-3">
                        <Link
                          to={`/orders/${order.id}`}
                          className="font-medium text-accent underline-offset-2 hover:underline"
                        >
                          {order.order_number}
                        </Link>
                      </td>
                      <td className="px-3 py-3 text-muted">{order.customer_name ?? "Walk-in"}</td>
                      <td className="px-3 py-3 text-right font-medium tabular">
                        {formatMoney(order.total, summary.currency)}
                      </td>
                      <td className="px-3 py-3">
                        <Badge tone={STATUS_TONE[order.status] ?? "neutral"}>
                          {statusLabel(order.status)}
                        </Badge>
                      </td>
                      <td className="px-5 py-3 text-right text-[11.5px] text-muted">
                        {formatDateTime(order.created_at)}
                      </td>
                    </tr>
                  ))}
                  {summary.recent_orders.length === 0 && (
                    <tr>
                      <td colSpan={5} className="px-5 py-8 text-center text-muted">
                        No orders recorded yet.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </CardBody>
        </Card>

        <Card>
          <CardHeader
            title="Low-stock alerts"
            description="At or below the reorder level."
            accent
            actions={
              <Link
                to="/inventory"
                className="text-[12px] font-medium text-accent hover:text-accent-strong"
              >
                Inventory
              </Link>
            }
          />
          <CardBody className="space-y-0 divide-y divide-line/70 px-0 py-0">
            {alerts.low_stock.length === 0 && (
              <p className="px-5 py-6 text-[13px] text-muted">
                All products are above their reorder level.
              </p>
            )}
            {alerts.low_stock.slice(0, 6).map((row) => {
              const out = row.stock_quantity === 0;
              return (
                <div key={row.product_id} className="flex items-start gap-2.5 px-5 py-2.5">
                  <AlertTriangle
                    className={`mt-0.5 size-[15px] shrink-0 ${
                      out ? "text-danger" : "text-brass"
                    }`}
                    aria-hidden
                  />
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-[12.5px] font-medium text-ink">{row.name}</p>
                    <p className="mt-0.5 text-[11px] text-muted">
                      {row.stock_quantity} in stock · reorder {row.suggested_reorder_quantity}
                    </p>
                  </div>
                  {out && (
                    <Badge tone="danger" className="shrink-0">
                      <StatusDot tone="danger" />
                      out
                    </Badge>
                  )}
                </div>
              );
            })}
          </CardBody>
        </Card>
      </div>
    </div>
  );
}
