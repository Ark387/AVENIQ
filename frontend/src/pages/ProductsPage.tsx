import { useCallback, useState, type FormEvent } from "react";
import { Pencil, Plus, Search, Tags, Trash2 } from "lucide-react";

import {
  archiveProduct,
  createCategory,
  createProduct,
  listCategories,
  listProducts,
  updateProduct,
} from "../api/business";
import type { Category, Product } from "../api/types";
import { errorMessage } from "../api/client";
import { useAuth } from "../auth/useAuth";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card, CardBody, CardHeader } from "../components/ui/Card";
import { Field, Input, Select, Textarea } from "../components/ui/Field";
import { ConfirmDialog, Modal } from "../components/ui/Overlay";
import { PageHeader } from "../components/ui/PageHeader";
import { EmptyState, ErrorState, PageSpinner } from "../components/ui/States";
import { useToast } from "../components/ui/Toast";
import { formatMoney } from "../lib/format";
import { useApi } from "../lib/useApi";

function stockTone(status: string): "positive" | "warning" | "danger" | "neutral" {
  if (status === "OUT_OF_STOCK") return "danger";
  if (status === "LOW_STOCK") return "warning";
  if (status === "IN_STOCK") return "positive";
  return "neutral";
}

export default function ProductsPage() {
  const { session } = useAuth();
  const { notify } = useToast();
  const [query, setQuery] = useState("");
  const [categoryId, setCategoryId] = useState("");
  const [lowStock, setLowStock] = useState(false);
  const [includeInactive, setIncludeInactive] = useState(false);
  const [editing, setEditing] = useState<Product | null | undefined>(undefined);
  const [archiving, setArchiving] = useState<Product | null>(null);
  const [busy, setBusy] = useState(false);
  const [categoryOpen, setCategoryOpen] = useState(false);

  const loadCategories = useCallback(() => listCategories(), []);
  const categories = useApi(loadCategories);
  const loadProducts = useCallback(
    () =>
      listProducts({
        q: query || undefined,
        category_id: categoryId ? Number(categoryId) : undefined,
        low_stock: lowStock,
        include_inactive: includeInactive,
      }),
    [query, categoryId, lowStock, includeInactive],
  );
  const products = useApi(loadProducts);
  const isOwner = session?.user.role === "OWNER";

  const reloadAll = () => {
    products.reload();
    categories.reload();
  };

  const confirmArchive = async () => {
    if (!archiving) return;
    setBusy(true);
    try {
      await archiveProduct(archiving.id);
      notify("Product archived", { tone: "success", description: archiving.name });
      setArchiving(null);
      products.reload();
    } catch (error) {
      notify("Could not archive product", { tone: "error", description: errorMessage(error) });
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Catalogue"
        title="Products"
        description="Catalogue records, pricing and reorder thresholds. Stock changes are audited through inventory."
        actions={
          isOwner ? (
            <>
              <Button variant="secondary" onClick={() => setCategoryOpen(true)}>
                <Tags className="size-4" aria-hidden /> Categories
              </Button>
              <Button onClick={() => setEditing(null)}>
                <Plus className="size-4" aria-hidden /> Add product
              </Button>
            </>
          ) : undefined
        }
      />

      <Card>
        <CardHeader
          title="Catalogue"
          description={`${products.data?.length ?? 0} matching products`}
          actions={
            <div className="flex flex-wrap items-center gap-2">
              <label className="flex items-center gap-1.5 text-xs text-muted">
                <input
                  type="checkbox"
                  checked={lowStock}
                  onChange={(event) => setLowStock(event.target.checked)}
                  className="accent-[#12776d]"
                />
                Low stock
              </label>
              <label className="flex items-center gap-1.5 text-xs text-muted">
                <input
                  type="checkbox"
                  checked={includeInactive}
                  onChange={(event) => setIncludeInactive(event.target.checked)}
                  className="accent-[#12776d]"
                />
                Archived
              </label>
            </div>
          }
        />
        <CardBody className="border-b border-line py-3">
          <div className="flex flex-col gap-2 sm:flex-row">
            <div className="relative flex-1">
              <Search
                className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted"
                aria-hidden
              />
              <Input
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                placeholder="Search name, SKU or description"
                className="pl-9"
                aria-label="Search products"
              />
            </div>
            <Select
              value={categoryId}
              onChange={(event) => setCategoryId(event.target.value)}
              aria-label="Filter by category"
              className="sm:w-56"
            >
              <option value="">All categories</option>
              {(categories.data ?? []).map((category) => (
                <option key={category.id} value={category.id}>
                  {category.name}
                </option>
              ))}
            </Select>
          </div>
        </CardBody>

        {products.loading && <PageSpinner label="Loading products…" />}
        {products.error && (
          <ErrorState
            title="Products unavailable"
            message={products.error.message}
            code={products.error.code}
            onRetry={products.reload}
          />
        )}
        {products.data && products.data.length === 0 && (
          <EmptyState
            title="No products found"
            description="Adjust the filters or add the first product for this shop."
            action={
              isOwner ? <Button onClick={() => setEditing(null)}>Add product</Button> : undefined
            }
          />
        )}
        {products.data && products.data.length > 0 && (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-line/85 text-left text-[11px] font-medium text-muted">
                  <th className="px-5 py-2.5 font-semibold">Product</th>
                  <th className="px-3 py-2.5 font-semibold">Category</th>
                  <th className="px-3 py-2.5 text-right font-semibold">Price</th>
                  <th className="px-3 py-2.5 text-right font-semibold">Stock</th>
                  <th className="px-3 py-2.5 font-semibold">Status</th>
                  {isOwner && <th className="px-5 py-2.5 text-right font-semibold">Actions</th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {products.data.map((product) => (
                  <tr key={product.id} className="hover:bg-panel/60">
                    <td className="px-5 py-3">
                      <p className="font-medium text-ink">{product.name}</p>
                      <p className="font-mono text-[11px] text-muted">{product.sku}</p>
                    </td>
                    <td className="px-3 py-3 text-muted">{product.category_name ?? "—"}</td>
                    <td className="px-3 py-3 text-right tabular">
                      {formatMoney(product.price, session?.shop.currency)}
                    </td>
                    <td className="px-3 py-3 text-right tabular">
                      {product.stock_quantity} {product.unit}
                    </td>
                    <td className="px-3 py-3">
                      <div className="flex flex-wrap gap-1.5">
                        <Badge tone={stockTone(product.stock_status)}>
                          {product.stock_status.replaceAll("_", " ")}
                        </Badge>
                        {!product.is_active && <Badge tone="neutral">Archived</Badge>}
                      </div>
                    </td>
                    {isOwner && (
                      <td className="px-5 py-3">
                        <div className="flex justify-end gap-1">
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => setEditing(product)}
                            aria-label={`Edit ${product.name}`}
                          >
                            <Pencil className="size-3.5" aria-hidden />
                          </Button>
                          {product.is_active && (
                            <Button
                              variant="ghost"
                              size="sm"
                              onClick={() => setArchiving(product)}
                              aria-label={`Archive ${product.name}`}
                            >
                              <Trash2 className="size-3.5 text-danger" aria-hidden />
                            </Button>
                          )}
                        </div>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {editing !== undefined && (
        <ProductFormModal
          product={editing}
          categories={categories.data ?? []}
          onClose={() => setEditing(undefined)}
          onSaved={() => {
            setEditing(undefined);
            reloadAll();
          }}
        />
      )}

      <CategoryModal
        open={categoryOpen}
        onClose={() => setCategoryOpen(false)}
        onSaved={() => {
          setCategoryOpen(false);
          categories.reload();
        }}
      />

      <ConfirmDialog
        open={archiving !== null}
        onClose={() => setArchiving(null)}
        onConfirm={confirmArchive}
        loading={busy}
        title="Archive product?"
        message={`${archiving?.name ?? "This product"} will be hidden from active lists. Existing orders and stock history are preserved.`}
        confirmLabel="Archive product"
      />
    </div>
  );
}

function ProductFormModal({
  product,
  categories,
  onClose,
  onSaved,
}: {
  product: Product | null;
  categories: Category[];
  onClose: () => void;
  onSaved: () => void;
}) {
  const { notify } = useToast();
  const [sku, setSku] = useState(product?.sku ?? "");
  const [name, setName] = useState(product?.name ?? "");
  const [category, setCategory] = useState(product?.category_id ? String(product.category_id) : "");
  const [price, setPrice] = useState(product?.price ?? "");
  const [cost, setCost] = useState(product?.cost_price ?? "0.00");
  const [stock, setStock] = useState(product?.stock_quantity ? String(product.stock_quantity) : "0");
  const [reorder, setReorder] = useState(String(product?.reorder_level ?? 0));
  const [unit, setUnit] = useState(product?.unit ?? "pcs");
  const [description, setDescription] = useState(product?.description ?? "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    const payload = {
      sku: sku.trim(),
      name: name.trim(),
      category_id: category ? Number(category) : null,
      description: description.trim() || null,
      price,
      cost_price: cost,
      reorder_level: Number(reorder),
      unit: unit.trim() || "pcs",
    };
    try {
      if (product) {
        await updateProduct(product.id, payload);
        notify("Product updated", { tone: "success", description: name });
      } else {
        await createProduct({ ...payload, stock_quantity: Number(stock) });
        notify("Product created", { tone: "success", description: name });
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
      title={product ? `Edit ${product.name}` : "Add product"}
      description="Prices and stock are stored by the backend; stock changes after creation go through inventory."
      wide
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={busy}>
            Cancel
          </Button>
          <Button type="submit" form="product-form" loading={busy}>
            {product ? "Save changes" : "Create product"}
          </Button>
        </>
      }
    >
      <form id="product-form" onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
        {error && (
          <p className="sm:col-span-2 rounded-lg border border-danger/20 bg-danger-soft px-3 py-2 text-sm text-danger">
            {error}
          </p>
        )}
        <Field label="SKU" htmlFor="product-sku">
          <Input
            id="product-sku"
            value={sku}
            onChange={(event) => setSku(event.target.value)}
            required
          />
        </Field>
        <Field label="Name" htmlFor="product-name">
          <Input
            id="product-name"
            value={name}
            onChange={(event) => setName(event.target.value)}
            required
          />
        </Field>
        <Field label="Category" htmlFor="product-category">
          <Select
            id="product-category"
            value={category}
            onChange={(event) => setCategory(event.target.value)}
          >
            <option value="">Uncategorised</option>
            {categories.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="Unit" htmlFor="product-unit">
          <Input
            id="product-unit"
            value={unit}
            onChange={(event) => setUnit(event.target.value)}
          />
        </Field>
        <Field label="Selling price" htmlFor="product-price">
          <Input
            id="product-price"
            type="number"
            min="0"
            step="0.01"
            value={price}
            onChange={(event) => setPrice(event.target.value)}
            required
          />
        </Field>
        <Field label="Cost price" htmlFor="product-cost">
          <Input
            id="product-cost"
            type="number"
            min="0"
            step="0.01"
            value={cost}
            onChange={(event) => setCost(event.target.value)}
          />
        </Field>
        {!product && (
          <Field label="Opening stock" htmlFor="product-stock">
            <Input
              id="product-stock"
              type="number"
              min="0"
              value={stock}
              onChange={(event) => setStock(event.target.value)}
            />
          </Field>
        )}
        <Field label="Reorder level" htmlFor="product-reorder">
          <Input
            id="product-reorder"
            type="number"
            min="0"
            value={reorder}
            onChange={(event) => setReorder(event.target.value)}
          />
        </Field>
        <Field label="Description" htmlFor="product-description" className="sm:col-span-2">
          <Textarea
            id="product-description"
            value={description}
            onChange={(event) => setDescription(event.target.value)}
          />
        </Field>
      </form>
    </Modal>
  );
}

function CategoryModal({
  open,
  onClose,
  onSaved,
}: {
  open: boolean;
  onClose: () => void;
  onSaved: () => void;
}) {
  const { notify } = useToast();
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    try {
      await createCategory({ name: name.trim(), description: description.trim() || null });
      notify("Category created", { tone: "success", description: name });
      setName("");
      setDescription("");
      onSaved();
    } catch (error) {
      notify("Could not create category", { tone: "error", description: errorMessage(error) });
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="New category"
      description="Categories group products in the catalogue and filters."
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={busy}>
            Cancel
          </Button>
          <Button type="submit" form="category-form" loading={busy}>
            Create category
          </Button>
        </>
      }
    >
      <form id="category-form" onSubmit={submit} className="space-y-4">
        <Field label="Name" htmlFor="category-name">
          <Input
            id="category-name"
            value={name}
            onChange={(event) => setName(event.target.value)}
            required
          />
        </Field>
        <Field label="Description" htmlFor="category-description">
          <Input
            id="category-description"
            value={description}
            onChange={(event) => setDescription(event.target.value)}
          />
        </Field>
      </form>
    </Modal>
  );
}
