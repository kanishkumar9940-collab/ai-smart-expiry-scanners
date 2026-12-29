import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, expect, test, vi } from "vitest";

import * as api from "../lib/api";
import type { DashboardSummary } from "../types/scan";
import { Dashboard } from "./Dashboard";

vi.mock("../lib/api", () => ({
  dashboard: vi.fn(),
}));

beforeEach(() => {
  vi.clearAllMocks();
});

test("displays confirmed product totals, expiry statuses, and expiring product details", async () => {
  const summary: DashboardSummary = {
    total_products: 4,
    expiring_soon_days: 30,
    expired: 1,
    expiring_soon: 1,
    not_expired: 1,
    unknown: 1,
    expiring_soon_items: [
      {
        id: "product-1",
        record_type: "product",
        product_name: "Aavin Milk",
        brand: "Aavin",
        category: "food",
        quantity: "500 ml",
        expiry_date: "2026-12-30",
      },
    ],
    notifications: [
      {
        id: "expired-1",
        record_type: "product",
        product_name: "Expired Oats",
        category: "food",
        quantity: "1 bag",
        expiry_date: "2026-12-01",
        days_remaining: -23,
        status: "EXPIRED",
      },
      {
        id: "week-1",
        record_type: "scan",
        product_name: "Week Milk",
        category: "food",
        quantity: "2",
        expiry_date: "2026-12-31",
        days_remaining: 7,
        status: "EXPIRING_WITHIN_7_DAYS",
      },
      {
        id: "month-1",
        record_type: "product",
        product_name: "Thirty Day Rice",
        category: "food",
        quantity: "5 kg",
        expiry_date: "2027-01-23",
        days_remaining: 30,
        status: "EXPIRING_WITHIN_30_DAYS",
      },
      {
        id: "valid-1",
        record_type: "product",
        product_name: "Shelf Stable Flour",
        category: "medicine",
        quantity: "10 tablets",
        expiry_date: "2027-01-24",
        days_remaining: 31,
        status: "VALID",
      },
      {
        id: "unknown-1",
        record_type: "scan",
        product_name: "Undated Soap",
        category: "other",
        quantity: null,
        expiry_date: null,
        days_remaining: null,
        status: "UNKNOWN",
      },
    ],
  };
  vi.mocked(api.dashboard)
    .mockResolvedValueOnce(summary)
    .mockResolvedValueOnce({
      ...summary,
      total_products: 5,
      not_expired: 2,
    });
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <Dashboard />
      </MemoryRouter>
    </QueryClientProvider>,
  );

  await screen.findByText("Total products");
  expect(screen.getByText("Total products").parentElement).toHaveTextContent("4");
  expect(screen.getByText("Expired", { selector: "p" }).parentElement).toHaveTextContent("1");
  expect(screen.getByText("Expiring soon", { selector: "p" }).parentElement).toHaveTextContent("1");
  expect(screen.getByText("Fresh", { selector: "p" }).parentElement).toHaveTextContent("1");
  expect(screen.getByText("Unknown", { selector: "p" }).parentElement).toHaveTextContent("1");
  expect(screen.getByText("Aavin Milk")).toBeInTheDocument();
  expect(screen.getByText("Aavin · food · 500 ml")).toBeInTheDocument();
  expect(screen.getByText("Expiry / best-before: 2026-12-30")).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: "Smart Expiry Notifications" }))
    .toBeInTheDocument();
  const expiredNotification = screen.getByRole("link", { name: /Expired Oats/ });
  expect(expiredNotification).toHaveAttribute("href", "/history#product-expired-1");
  expect(expiredNotification).toHaveTextContent("Category: food");
  expect(expiredNotification).toHaveTextContent("Quantity: 1 bag");
  expect(expiredNotification).toHaveTextContent("Status: Expired");
  expect(screen.getByRole("region", { name: "Expired" })).toHaveClass("border-red-300");
  expect(screen.getByRole("region", { name: "Expiring within 7 days" })).toHaveClass(
    "border-orange-300",
  );
  expect(screen.getByRole("region", { name: "Expiring in 8-30 days" })).toHaveClass(
    "border-yellow-300",
  );
  expect(screen.getByRole("region", { name: "Fresh" })).toHaveClass("border-green-300");
  const undatedNotification = screen.getByRole("link", { name: /Undated Soap/ });
  expect(undatedNotification).toHaveAttribute("href", "/history#scan-unknown-1");
  expect(undatedNotification).toHaveTextContent("Category: other");
  expect(undatedNotification).toHaveTextContent("Quantity: Not recorded");
  expect(undatedNotification).toHaveTextContent("Days remaining: Not detected");
  expect(screen.getByRole("link", { name: /Shelf Stable Flour/ })).toHaveTextContent(
    "Quantity: 10 tablets",
  );

  await queryClient.invalidateQueries({ queryKey: ["dashboard"] });
  await waitFor(() => {
    expect(screen.getByText("Total products").parentElement).toHaveTextContent("5");
    expect(screen.getByText("Fresh").parentElement).toHaveTextContent("2");
  });
  expect(api.dashboard).toHaveBeenCalledTimes(2);
});
