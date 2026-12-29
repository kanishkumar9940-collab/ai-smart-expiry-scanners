import { QueryClient, QueryClientProvider, useQuery } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { expect, test, vi } from "vitest";

import * as api from "../lib/api";
import type { AnalyzeResult, DashboardSummary } from "../types/scan";
import { Scan } from "./Scan";

vi.mock("../lib/api", () => ({
  analyze: vi.fn(),
  dashboard: vi.fn(),
  importScans: vi.fn(),
}));

function dashboard(total_products: number): DashboardSummary {
  return {
    total_products,
    expiring_soon_days: 30,
    expired: 0,
    expiring_soon: 0,
    not_expired: total_products,
    unknown: 0,
    expiring_soon_items: [],
    notifications: [],
  };
}

function DashboardCount() {
  const query = useQuery({ queryKey: ["dashboard"], queryFn: api.dashboard });
  return <p>Dashboard product count: {query.data?.total_products ?? "Loading"}</p>;
}

test("saves confirmed scan data and refreshes the dashboard query", async () => {
  const analysis: AnalyzeResult = {
    product_name: "Milk",
    batch_number: null,
    quantity: 1,
    category: "food",
    mfg_date: null,
    expiry_date: "2027-01-01",
    source: "printed",
    status: "NOT_EXPIRED",
    raw_text: "Milk EXP 01/01/2027",
    needs_confirmation: true,
    needs_correction: false,
    items: [
      {
        product_name: "Milk",
        batch_number: null,
        quantity: 1,
        category: "food",
        mfg_date: null,
        expiry_date: "2027-01-01",
        source: "printed",
        status: "NOT_EXPIRED",
        raw_text: "Milk EXP 01/01/2027",
        needs_confirmation: true,
        needs_correction: false,
      },
    ],
    invoice_fingerprint: "a".repeat(64),
  };
  vi.mocked(api.analyze).mockResolvedValue(analysis);
  vi.mocked(api.importScans).mockResolvedValue({
    inserted: 1,
    updated: 0,
    unchanged: 0,
    rejected: 0,
    rejected_items: [],
    idempotent: false,
  });
  vi.mocked(api.dashboard)
    .mockResolvedValueOnce(dashboard(0))
    .mockResolvedValueOnce(dashboard(1));

  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={["/scan"]}>
        <DashboardCount />
        <Scan />
      </MemoryRouter>
    </QueryClientProvider>,
  );

  fireEvent.change(screen.getByLabelText("Upload file"), {
    target: { files: [new File(["Milk EXP"], "invoice.txt", { type: "text/plain" })] },
  });
  await screen.findByText("Item 1");
  expect(api.importScans).not.toHaveBeenCalled();

  fireEvent.click(screen.getByRole("button", { name: "Save 1 item" }));

  expect(await screen.findByRole("status")).toHaveTextContent(
    "Confirmed scan details saved successfully.",
  );
  await waitFor(() => {
    expect(screen.getByText("Dashboard product count: 1")).toBeInTheDocument();
  });
  expect(api.importScans).toHaveBeenCalledWith(
    "a".repeat(64),
    [expect.objectContaining({ product_name: "Milk", category: "food" })],
  );
  expect(api.dashboard).toHaveBeenCalledTimes(2);
});
