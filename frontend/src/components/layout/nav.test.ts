import { describe, expect, it } from "vitest";

import { findNavTitle, navSections } from "./nav";

describe("role-aware navigation", () => {
  it("gives owners shop settings and owner approvals", () => {
    const sections = navSections("OWNER");
    const items = sections.flatMap((section) => section.items);
    expect(items.some((item) => item.to === "/settings")).toBe(true);
    expect(items.find((item) => item.to === "/approvals")?.label).toBe("Approvals");
  });

  it("hides settings and relabels approvals for staff", () => {
    const sections = navSections("STAFF");
    const items = sections.flatMap((section) => section.items);
    expect(items.some((item) => item.to === "/settings")).toBe(false);
    expect(items.find((item) => item.to === "/approvals")?.label).toBe("My requests");
  });

  it("resolves nested route titles", () => {
    expect(findNavTitle("/")).toBe("Dashboard");
    expect(findNavTitle("/orders/42")).toBe("Orders");
    expect(findNavTitle("/unknown")).toBe("AVENIQ");
  });
});
