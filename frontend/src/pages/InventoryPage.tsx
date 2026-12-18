import { useCallback, useState, type FormEvent } from "react";
import { ArrowDownUp, Search } from "lucide-react";

import { adjustStock, listInventory, listStockMovements } from "../api/business";
import { errorMessage } from "../api/client";
import type { InventoryRow } from "../api/types";
import { useAuth } from "../auth/useAuth";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card, CardBody, CardHeader } from "../components/ui/Card";
import { Field, Input, Select } from "../components/ui/Field";
import { Modal } from "../components/ui/Overlay";
import { PageHeader } from "../components/ui/PageHeader";
import { EmptyState, ErrorState, PageSpinner } from "../components/ui/States";
import { useToast } from "../components/ui/Toast";
import { formatDateTime } from "../lib/format";
import { useApi } from "../lib/useApi";

export default function InventoryPage() {
  const { session } = useAuth();
  const { notify } = useToast();
  const [query, setQuery] = useState("");
  const [lowOnly, setLowOnly] = useState(false);
  const [adjusting, setAdjusting] = useState<InventoryRow | null>(null);

  const loadInventory = useCallback(
    () => listInventory({ q: query || undefined, low_stock: lowOnly }),
    [query, lowOnly],
  );
  const loadMovements = useCallback(() => listStockMovements(undefined, 50), []);
  const inventory = useApi(loadInventory);
  const movements = useApi(loadMovements);
  const isOwner = session?.user.role === "OWNER";

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Catalogue"
        title="Inventory"
        description="Live stock by product, reorder thresholds and every audited stock movement."
      />

      <Card>
        <CardHeader
          title="Stock levels"
          description={`${inventory.data?.length ?? 0} products`}
          actions={
            <label className="flex items-center gap-1.5 text-xs text-muted">
              <input
                type="checkbox"
                checked={lowOnly}
                onChange={(event) => setLowOnly(event.target.checked)}
                className="accent-[#12776d]"
              />
              Low stock only
            </label>
          }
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
              placeholder="Search stock by name or SKU"
              className="pl-9"
              aria-label="Search inventory"
            />
          </div>
        </CardBody>
        {inventory.loading && <PageSpinner label="Loading stock…" />}
        {inventory.error && (
          <ErrorState
            message={inventory.error.message}
            code={inventory.error.code}
            onRetry={inventory.reload}
          />
        )}
        {inventory.data && inventory.data.length === 0 && (
          <EmptyState title="No stock rows" description="No products match this filter." />
        )}
        {inventory.data && inventory.data.length > 0 && (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-line/85 text-left text-[11px] font-medium text-muted">
                  <th className="px-5 py-2.5 font-semibold">Product</th>
                  <th className="px-3 py-2.5 font-semibold">Category</th>
                  <th className="px-3 py-2.5 text-right font-semibold">On hand</th>
                  <th className="px-3 py-2.5 text-right font-semibold">Reorder at</th>
                  <th className="px-3 py-2.5 font-semibold">Status</th>
                  <th className="px-5 py-2.5 text-right font-semibold">Suggested</th>
                  {isOwner && <th className="px-5 py-2.5 text-right font-semibold">Adjust</th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {inventory.data.map((row) => (
                  <tr key={row.product_id} className="hover:bg-panel/60">
                    <td className="px-5 py-3">
                      <p className="font-medium text-ink">{row.name}</p>
                      <p className="font-mono text-[11px] text-muted">{row.sku}</p>
                    </td>
                    <td className="px-3 py-3 text-muted">{row.category_name ?? "—"}</td>
                    <td className="px-3 py-3 text-right tabular">
                      {row.stock_quantity} {row.unit}
                    </td>
                    <td className="px-3 py-3 text-right tabular">{row.reorder_level}</td>
                    <td className="px-3 py-3">
                      <Badge
                        tone={
                          row.stock_status === "OUT_OF_STOCK"
                            ? "danger"
                            : row.stock_status === "LOW_STOCK"
                              ? "warning"
                              : "positive"
                        }
                      >
                        {row.stock_status.replaceAll("_", " ")}
                      </Badge>
                    </td>
                    <td className="px-5 py-3 text-right tabular text-muted">
                      {row.suggested_reorder_quantity || "—"}
                    </td>
                    {isOwner && (
                      <td className="px-5 py-3 text-right">
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => setAdjusting(row)}
                          aria-label={`Adjust ${row.name}`}
                        >
                          <ArrowDownUp className="size-3.5" aria-hidden />
                        </Button>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Card>
        <CardHeader title="Stock movements" description="Newest audited movements first." />
        {movements.loading && <PageSpinner label="Loading movements…" />}
        {movements.error && (
          <ErrorState
            message={movements.error.message}
            code={movements.error.code}
            onRetry={movements.reload}
          />
        )}
        {movements.data && movements.data.items.length === 0 && (
          <EmptyState title="No stock movements" description="Adjustments and order completions appear here." />
        )}
        {movements.data && movements.data.items.length > 0 && (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-line/85 text-left text-[11px] font-medium text-muted">
                  <th className="px-5 py-2.5 font-semibold">Product</th>
                  <th className="px-3 py-2.5 font-semibold">Type</th>
                  <th className="px-3 py-2.5 text-right font-semibold">Quantity</th>
                  <th className="px-3 py-2.5 font-semibold">Reference</th>
                  <th className="px-5 py-2.5 text-right font-semibold">When</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {movements.data.items.map((movement) => (
                  <tr key={movement.id}>
                    <td className="px-5 py-3 font-medium text-ink">{movement.product_name}</td>
                    <td className="px-3 py-3">
                      <Badge
                        tone={
                          movement.movement_type === "IN"
                            ? "positive"
                            : movement.movement_type === "OUT"
                              ? "warning"
                              : "neutral"
                        }
                      >
                        {movement.movement_type}
                      </Badge>
                    </td>
                    <td className="px-3 py-3 text-right tabular">{movement.quantity}</td>
                    <td className="px-3 py-3 text-muted">{movement.reference_type}</td>
                    <td className="px-5 py-3 text-right text-xs text-muted">
                      {formatDateTime(movement.created_at)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {adjusting && (
        <AdjustStockModal
          row={adjusting}
          onClose={() => setAdjusting(null)}
          onSaved={() => {
            setAdjusting(null);
            inventory.reload();
            movements.reload();
            notify("Stock adjusted", { tone: "success" });
          }}
        />
      )}
    </div>
  );
}

function AdjustStockModal({
  row,
  onClose,
  onSaved,
}: {
  row: InventoryRow;
  onClose: () => void;
  onSaved: () => void;
}) {
  const { notify } = useToast();
  const [mode, setMode] = useState<"IN" | "OUT" | "SET">("IN");
  const [quantity, setQuantity] = useState("1");
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    const amount = Number(quantity);
    if (!Number.isFinite(amount) || amount < 0) {
      setError("Enter a valid quantity.");
      return;
    }
    let delta = amount;
    if (mode === "OUT") delta = -amount;
    if (mode === "SET") delta = amount - row.stock_quantity;
    if (delta === 0) {
      setError("That would not change the stock level.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await adjustStock({ product_id: row.product_id, quantity: delta, reason: reason.trim() });
      onSaved();
    } catch (caught) {
      const message = errorMessage(caught);
      setError(message);
      notify("Stock adjustment failed", { tone: "error", description: message });
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal
      open
      onClose={onClose}
      title={`Adjust stock · ${row.name}`}
      description={`Current stock: ${row.stock_quantity} ${row.unit}. Every adjustment is audited.`}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={busy}>
            Cancel
          </Button>
          <Button type="submit" form="stock-form" loading={busy}>
            Apply adjustment
          </Button>
        </>
      }
    >
      <form id="stock-form" onSubmit={submit} className="space-y-4">
        {error && (
          <p className="rounded-lg border border-danger/20 bg-danger-soft px-3 py-2 text-sm text-danger">
            {error}
          </p>
        )}
        <Field label="Movement" htmlFor="stock-mode">
          <Select
            id="stock-mode"
            value={mode}
            onChange={(event) => setMode(event.target.value as "IN" | "OUT" | "SET")}
          >
            <option value="IN">Add stock</option>
            <option value="OUT">Remove stock</option>
            <option value="SET">Set exact quantity</option>
          </Select>
        </Field>
        <Field label="Quantity" htmlFor="stock-quantity">
          <Input
            id="stock-quantity"
            type="number"
            min="0"
            value={quantity}
            onChange={(event) => setQuantity(event.target.value)}
            required
          />
        </Field>
        <Field label="Reason" htmlFor="stock-reason" hint="Minimum 3 characters; stored in the audit trail.">
          <Input
            id="stock-reason"
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            required
            minLength={3}
          />
        </Field>
      </form>
    </Modal>
  );
}
