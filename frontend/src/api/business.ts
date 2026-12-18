import api from "./client";
import type {
  Category,
  Customer,
  CustomerInput,
  CustomerWithBalance,
  DailyReport,
  DashboardAlerts,
  DashboardSummary,
  InventoryReport,
  InventoryRow,
  KhataSummary,
  LedgerList,
  Order,
  OrderCreateInput,
  OrderList,
  OrderStatus,
  PaymentInput,
  Product,
  ProductInput,
  SalesReport,
  SalesTrendPoint,
  StockMovementList,
  TopProductRow,
} from "./types";

export async function listProducts(params?: {
  q?: string;
  category_id?: number;
  include_inactive?: boolean;
  low_stock?: boolean;
}): Promise<Product[]> {
  const { data } = await api.get<Product[]>("/products", { params });
  return data;
}

export async function createProduct(payload: ProductInput): Promise<Product> {
  const { data } = await api.post<Product>("/products", payload);
  return data;
}

export async function updateProduct(
  productId: number,
  payload: Partial<ProductInput>,
): Promise<Product> {
  const { data } = await api.put<Product>(`/products/${productId}`, payload);
  return data;
}

export async function archiveProduct(productId: number): Promise<Product> {
  const { data } = await api.delete<Product>(`/products/${productId}`);
  return data;
}

export async function listCategories(): Promise<Category[]> {
  const { data } = await api.get<Category[]>("/categories");
  return data;
}

export async function createCategory(payload: {
  name: string;
  description?: string | null;
}): Promise<Category> {
  const { data } = await api.post<Category>("/categories", payload);
  return data;
}

export async function listInventory(params?: {
  q?: string;
  low_stock?: boolean;
}): Promise<InventoryRow[]> {
  const { data } = await api.get<InventoryRow[]>("/inventory", { params });
  return data;
}

export async function listStockMovements(
  productId?: number,
  limit = 50,
): Promise<StockMovementList> {
  const { data } = await api.get<StockMovementList>("/inventory/movements", {
    params: { product_id: productId, limit },
  });
  return data;
}

export async function adjustStock(payload: {
  product_id: number;
  quantity: number;
  reason: string;
}): Promise<InventoryRow> {
  const { data } = await api.post<InventoryRow>("/inventory/adjustments", payload);
  return data;
}

export async function listCustomers(q?: string): Promise<CustomerWithBalance[]> {
  const { data } = await api.get<CustomerWithBalance[]>("/customers", { params: { q } });
  return data;
}

export async function getCustomer(customerId: number): Promise<CustomerWithBalance> {
  const { data } = await api.get<CustomerWithBalance>(`/customers/${customerId}`);
  return data;
}

export async function createCustomer(payload: CustomerInput): Promise<Customer> {
  const { data } = await api.post<Customer>("/customers", payload);
  return data;
}

export async function updateCustomer(
  customerId: number,
  payload: Partial<CustomerInput>,
): Promise<Customer> {
  const { data } = await api.put<Customer>(`/customers/${customerId}`, payload);
  return data;
}

export async function listCustomerOrders(customerId: number): Promise<OrderList> {
  const { data } = await api.get<OrderList>(`/customers/${customerId}/orders`);
  return data;
}

export async function listCustomerLedger(customerId: number): Promise<LedgerList> {
  const { data } = await api.get<LedgerList>(`/customers/${customerId}/ledger`);
  return data;
}

export async function listOrders(params?: {
  status?: OrderStatus;
  customer_id?: number;
  limit?: number;
  offset?: number;
}): Promise<OrderList> {
  const { data } = await api.get<OrderList>("/orders", { params });
  return data;
}

export async function getOrder(orderId: number): Promise<Order> {
  const { data } = await api.get<Order>(`/orders/${orderId}`);
  return data;
}

export async function createOrder(payload: OrderCreateInput): Promise<Order> {
  const { data } = await api.post<Order>("/orders", payload);
  return data;
}

export async function orderAction(
  orderId: number,
  action: "submit" | "approve" | "complete" | "cancel",
): Promise<Order> {
  const { data } = await api.post<Order>(`/orders/${orderId}/${action}`);
  return data;
}

export async function getKhataSummary(): Promise<KhataSummary> {
  const { data } = await api.get<KhataSummary>("/khata/summary");
  return data;
}

export async function recordPayment(payload: PaymentInput): Promise<void> {
  await api.post("/khata/payments", payload);
}

export async function getDashboardSummary(): Promise<DashboardSummary> {
  const { data } = await api.get<DashboardSummary>("/dashboard/summary");
  return data;
}

export async function getSalesTrend(days = 7): Promise<SalesTrendPoint[]> {
  const { data } = await api.get<SalesTrendPoint[]>("/dashboard/sales-trend", {
    params: { days },
  });
  return data;
}

export async function getTopProducts(limit = 5): Promise<TopProductRow[]> {
  const { data } = await api.get<TopProductRow[]>("/dashboard/top-products", {
    params: { limit },
  });
  return data;
}

export async function getDashboardAlerts(): Promise<DashboardAlerts> {
  const { data } = await api.get<DashboardAlerts>("/dashboard/alerts");
  return data;
}

export async function getDailyReport(): Promise<DailyReport> {
  const { data } = await api.get<DailyReport>("/reports/daily");
  return data;
}

export async function getSalesReport(days = 30): Promise<SalesReport> {
  const { data } = await api.get<SalesReport>("/reports/sales", { params: { days } });
  return data;
}

export async function getInventoryReport(): Promise<InventoryReport> {
  const { data } = await api.get<InventoryReport>("/reports/inventory");
  return data;
}
