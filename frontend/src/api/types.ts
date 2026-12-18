/** Typed contracts for the AVENIQ API. */

export type UserRole = "OWNER" | "STAFF";
export type OrderStatus = "DRAFT" | "PENDING_APPROVAL" | "APPROVED" | "COMPLETED" | "CANCELLED";
export type PaymentType = "CASH" | "CREDIT";
export type RunStatus = "RUNNING" | "WAITING_APPROVAL" | "COMPLETED" | "FAILED" | "CANCELLED";

export interface AuthUser {
  id: number;
  name: string;
  email: string;
  role: UserRole;
  shop_id: number | null;
  is_active: boolean;
}

export interface Shop {
  id: number;
  shop_name: string;
  currency: string;
  owner_id: number | null;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: AuthUser;
  shop: Shop;
}

export interface MeResponse {
  user: AuthUser;
  shop: Shop;
}

export type ProviderRole = "primary" | "fallback" | "offline" | "available";

export interface ProviderState {
  name: string;
  role: ProviderRole;
  model: string;
  configured: boolean;
  available: boolean;
}

export interface LastLlmError {
  category: string;
  provider: string | null;
  at: string;
}

export interface LlmStatus {
  mode: string;
  effective_mode: string;
  primary_provider: string;
  fallback_provider: string | null;
  selected_provider: string;
  fallback_enabled: boolean;
  providers: ProviderState[];
  last_error: LastLlmError | null;
}

export interface SafeSettings {
  currency: string;
  llm_mode: string;
  llm_timeout_seconds: number;
}

export interface HealthStatus {
  status: string;
  app: string;
  version: string;
  database: string;
  llm_mode: string;
}

export interface ValidationIssue {
  loc: Array<string | number>;
  msg: string;
  type?: string;
}

export interface Category {
  id: number;
  name: string;
  description: string | null;
}

export interface Product {
  id: number;
  shop_id: number;
  category_id: number | null;
  category_name: string | null;
  sku: string;
  name: string;
  description: string | null;
  price: string;
  cost_price: string;
  stock_quantity: number;
  reorder_level: number;
  unit: string;
  is_active: boolean;
  is_low_stock: boolean;
  stock_status: string;
  version: number;
  created_at: string;
}

export interface ProductInput {
  sku: string;
  name: string;
  category_id: number | null;
  description?: string | null;
  price: string;
  cost_price?: string;
  stock_quantity?: number;
  reorder_level?: number;
  unit?: string;
  is_active?: boolean;
}

export interface InventoryRow {
  product_id: number;
  sku: string;
  name: string;
  category_name: string | null;
  stock_quantity: number;
  reorder_level: number;
  unit: string;
  price: string;
  stock_status: string;
  suggested_reorder_quantity: number;
}

export interface StockMovement {
  id: number;
  product_id: number;
  product_name: string;
  movement_type: "IN" | "OUT" | "ADJUSTMENT";
  quantity: number;
  reference_type: string;
  reference_id: number | null;
  note: string | null;
  created_at: string;
}

export interface StockMovementList {
  items: StockMovement[];
  total: number;
}

export interface Customer {
  id: number;
  name: string;
  phone: string;
  address: string | null;
  notes: string | null;
  created_at: string;
}

export interface CustomerWithBalance extends Customer {
  balance: string;
  orders_count: number;
}

export interface CustomerInput {
  name: string;
  phone: string;
  address?: string | null;
  notes?: string | null;
}

export interface OrderItem {
  id: number;
  product_id: number;
  product_name: string;
  quantity: number;
  unit_price: string;
  line_total: string;
}

export interface Order {
  id: number;
  order_number: string;
  customer_id: number | null;
  customer_name: string | null;
  subtotal: string;
  discount: string;
  total: string;
  status: OrderStatus;
  payment_type: PaymentType;
  notes: string | null;
  created_by: number | null;
  approved_by: number | null;
  created_at: string;
  approved_at: string | null;
  completed_at: string | null;
  cancelled_at: string | null;
  items: OrderItem[];
}

export interface OrderList {
  items: Order[];
  total: number;
}

export interface OrderCreateInput {
  customer_id: number | null;
  items: Array<{ product_id: number; quantity: number }>;
  discount?: string;
  payment_type: PaymentType;
  notes?: string | null;
  idempotency_key?: string;
}

export interface LedgerEntry {
  id: number;
  customer_id: number;
  order_id: number | null;
  entry_type: "DEBIT" | "CREDIT";
  source: "SALE" | "PAYMENT" | "ADJUSTMENT" | "REVERSAL" | "OPENING";
  amount: string;
  description: string;
  reference: string | null;
  created_by: number | null;
  approved_by: number | null;
  created_at: string;
}

export interface LedgerList {
  customer_id: number;
  balance: string;
  transactions: LedgerEntry[];
}

export interface KhataCustomerRow {
  customer_id: number;
  customer_name: string;
  phone: string;
  balance: string;
}

export interface KhataSummary {
  outstanding_total: string;
  payments_today: string;
  customers_with_balance: number;
  customers: KhataCustomerRow[];
}

export interface PaymentInput {
  customer_id: number;
  amount: string;
  reference?: string | null;
  description?: string | null;
  idempotency_key?: string;
}

export interface RecentOrderRow {
  id: number;
  order_number: string;
  customer_name: string | null;
  total: string;
  status: string;
  created_at: string;
}

export interface DashboardSummary {
  date: string;
  currency: string;
  today_sales: string;
  today_orders: number;
  outstanding_credit: string;
  low_stock_count: number;
  pending_approvals: number;
  recent_orders: RecentOrderRow[];
}

export interface SalesTrendPoint {
  date: string;
  sales: string;
  orders: number;
}

export interface TopProductRow {
  product_id: number;
  product_name: string;
  quantity_sold: number;
  revenue: string;
}

export interface LowStockRow {
  product_id: number;
  name: string;
  sku: string;
  stock_quantity: number;
  reorder_level: number;
  suggested_reorder_quantity: number;
}

export interface DashboardAlerts {
  low_stock: LowStockRow[];
  out_of_stock: LowStockRow[];
  pending_approval_orders: number;
}

export interface DailyReport {
  date: string;
  currency: string;
  sales_total: string;
  orders_completed: number;
  average_order_value: string;
  payments_received: string;
  new_credit_issued: string;
  outstanding_credit: string;
  low_stock_products: number;
  out_of_stock_products: number;
}

export interface SalesReport {
  days: number;
  trend: SalesTrendPoint[];
  total_sales: string;
  total_orders: number;
  top_products: TopProductRow[];
}

export interface InventoryReport {
  inventory_value: string;
  low_stock_count: number;
  out_of_stock_count: number;
  rows: InventoryRow[];
}

export interface AgentTurn {
  conversation_id: number;
  run_id: number;
  status: RunStatus;
  response: string;
  intent: string | null;
  agents: string[];
  provider: string | null;
  approval_id: number | null;
  error_code: string | null;
  started_at: string | null;
  completed_at: string | null;
}

export interface AgentTurnAccepted {
  conversation_id: number;
  run_id: number;
  status: RunStatus;
  created_at: string;
  stream_url: string;
  events_url: string;
  run_url: string;
}

export interface ConversationSummary {
  conversation_id: number;
  title: string;
  message_count: number;
  last_message_preview: string | null;
  last_message_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface ConversationList {
  items: ConversationSummary[];
  total: number;
}

export interface AgentRun {
  run_id: number;
  conversation_id: number;
  status: RunStatus;
  detected_intent: string | null;
  agents: string[];
  provider: string | null;
  approval_id: number | null;
  final_response: string | null;
  error_code: string | null;
  started_at: string;
  completed_at: string | null;
}

export interface ConversationDetail extends ConversationSummary {
  latest_run: AgentRun | null;
  pending_approval: Approval | null;
}

export interface AgentMessage {
  id: number;
  sender: "USER" | "ASSISTANT" | "SYSTEM";
  content: string;
  metadata: { run_id?: number; approval_id?: number };
  created_at: string;
}

export interface MessageList {
  conversation_id: number;
  items: AgentMessage[];
  has_more: boolean;
}

export interface AgentEvent {
  id: number;
  agent_name: string;
  event_type: string;
  tool_name: string | null;
  status: string;
  summary: string | null;
  created_at: string;
}

export interface AgentEventList {
  run_id: number;
  items: AgentEvent[];
  next_after_id: number;
  has_more: boolean;
  run_status: RunStatus;
}

export interface UserRef {
  user_id: number;
  name: string;
}

export interface Approval {
  approval_id: number;
  action_type: string;
  status: "PENDING" | "APPROVED" | "REJECTED";
  summary: string | null;
  display: Record<string, unknown>;
  requested_by: UserRef;
  decision_by: UserRef | null;
  requested_at: string;
  decided_at: string | null;
  result: "EXECUTED" | "STALE" | "FAILED" | "EXECUTING" | null;
  conversation_id: number | null;
  run_id: number | null;
}

export interface ApprovalList {
  items: Approval[];
  total: number;
}
