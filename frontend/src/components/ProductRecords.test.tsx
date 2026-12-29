import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import * as api from "../lib/api";
import type { ProductRecord } from "../types/scan";
import { ProductRecords } from "./ProductRecords";

vi.mock("../lib/api", () => ({
  deleteProduct: vi.fn(),
  listProducts: vi.fn(),
  updateProduct: vi.fn(),
}));

const product: ProductRecord = {
  id: "product-1",
  submission_id: "submission-1",
  product_index: 0,
  product_name: "Aavin Milk",
  brand: "Aavin",
  category: "food",
  mfg_date: null,
  packing_date: null,
  expiry_date: "2027-01-01",
  best_before_date: null,
  best_before_duration: null,
  batch_number: null,
  mrp: null,
  quantity: null,
  ingredients: null,
  other_information: null,
  detected_label: null,
  detection_confidence: null,
  ocr_confidence: null,
  ocr_text: null,
  expiry_status: "VALID",
  image_url: null,
  created_at: "2026-12-24T00:00:00Z",
  updated_at: "2026-12-24T00:00:00Z",
};

const originalScrollIntoView = Object.getOwnPropertyDescriptor(
  HTMLElement.prototype,
  "scrollIntoView",
);

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(api.listProducts).mockResolvedValue({ items: [product], total: 1 });
});

afterEach(() => {
  if (originalScrollIntoView) {
    Object.defineProperty(
      HTMLElement.prototype,
      "scrollIntoView",
      originalScrollIntoView,
    );
  } else {
    Reflect.deleteProperty(HTMLElement.prototype, "scrollIntoView");
  }
});

test("scrolls to the saved product named by a notification history link", async () => {
  const scrollIntoView = vi.fn();
  Object.defineProperty(HTMLElement.prototype, "scrollIntoView", {
    configurable: true,
    value: scrollIntoView,
  });
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={["/history#product-product-1"]}>
        <ProductRecords />
      </MemoryRouter>
    </QueryClientProvider>,
  );

  expect(await screen.findByText("Aavin Milk")).toBeInTheDocument();
  const productCard = document.getElementById("product-product-1");
  expect(productCard).toBeInTheDocument();
  await waitFor(() => expect(scrollIntoView).toHaveBeenCalledWith(
    { behavior: "smooth", block: "center" },
  ));
});
