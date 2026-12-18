import {
  BarChart3,
  Boxes,
  LayoutDashboard,
  Package,
  Settings,
  ShieldCheck,
  ShoppingCart,
  Sparkles,
  Users,
  Wallet,
  type LucideIcon,
} from "lucide-react";

import type { UserRole } from "../../api/types";

export interface NavItem {
  to: string;
  label: string;
  icon: LucideIcon;
  description: string;
  end?: boolean;
  ownerOnly?: boolean;
}

export interface NavSection {
  label: string;
  items: NavItem[];
}

const OPERATE: NavItem[] = [
  {
    to: "/",
    label: "Dashboard",
    icon: LayoutDashboard,
    description: "Sales, credit, stock and order metrics from the live database.",
    end: true,
  },
  {
    to: "/assistant",
    label: "AI assistant",
    icon: Sparkles,
    description: "Ask AVENIQ to run orders, credit and inventory operations.",
  },
  {
    to: "/orders",
    label: "Orders",
    icon: ShoppingCart,
    description: "Create, approve, complete and cancel customer orders.",
  },
  {
    to: "/khata",
    label: "Khata",
    icon: Wallet,
    description: "Customer credit balances, ledger history and payments.",
  },
];

const CATALOG: NavItem[] = [
  {
    to: "/products",
    label: "Products",
    icon: Package,
    description: "Catalogue, categories, pricing and reorder thresholds.",
  },
  {
    to: "/inventory",
    label: "Inventory",
    icon: Boxes,
    description: "Stock levels, low-stock alerts and movement history.",
  },
  {
    to: "/customers",
    label: "Customers",
    icon: Users,
    description: "Customer records, contact details and account history.",
  },
];

const INTELLIGENCE: NavItem[] = [
  {
    to: "/reports",
    label: "Reports",
    icon: BarChart3,
    description: "Daily sales, payments and inventory reporting.",
  },
  {
    to: "/approvals",
    label: "Approvals",
    icon: ShieldCheck,
    description: "Owner decisions for money- and stock-moving actions.",
  },
];

const SETTINGS: NavItem = {
  to: "/settings",
  label: "Settings",
  icon: Settings,
  description: "Shop profile and AI provider configuration.",
  ownerOnly: true,
};

export function navSections(role: UserRole): NavSection[] {
  const approvals = INTELLIGENCE.map((item) =>
    item.to === "/approvals" && role === "STAFF"
      ? { ...item, label: "My requests" }
      : item,
  );

  const sections: NavSection[] = [
    { label: "Operate", items: OPERATE },
    { label: "Catalogue", items: CATALOG },
    { label: "Intelligence", items: approvals },
  ];

  if (role === "OWNER") {
    sections.push({ label: "System", items: [SETTINGS] });
  }
  return sections;
}

const BASE_LABELS: Record<string, string> = Object.fromEntries(
  [...OPERATE, ...CATALOG, ...INTELLIGENCE, SETTINGS].map((item) => [item.to, item.label]),
);

/** Resolve the shell title for a nested route such as /orders/12. */
export function findNavTitle(pathname: string): string {
  if (pathname === "/") return "Dashboard";
  const match = Object.keys(BASE_LABELS)
    .filter((path) => path !== "/" && pathname.startsWith(path))
    .sort((a, b) => b.length - a.length)[0];
  return match ? BASE_LABELS[match] : "AVENIQ";
}

export function moduleLinks(): NavItem[] {
  return [...OPERATE.slice(1), ...CATALOG, ...INTELLIGENCE];
}
