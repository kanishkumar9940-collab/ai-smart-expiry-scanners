import { fireEvent, render, screen } from "@testing-library/react";
import { expect, test, vi } from "vitest";

import type { ProductAnalysis } from "../types/scan";
import { ProductPreview } from "./ProductPreview";

const analysis: ProductAnalysis = {
  analysis_id: "9b16c1d5-0c65-4f66-8130-43f87270db27",
  status: "complete",
  product_count: 1,
  as_of_date: "2026-01-01",
  expiring_soon_days: 30,
  image_width: 400,
  image_height: 300,
  message: null,
  products: [
    {
      product_index: 0,
      detected_label: "physical milk packet",
      detection_confidence: 0.92,
      bounding_box: { x_min: 10, y_min: 20, x_max: 200, y_max: 280 },
      product_name: "Aavin Milk",
      brand: "Aavin",
      category: "food",
      mfg_date: "2025-12-01",
      packing_date: null,
      expiry_date: "2026-01-01",
      best_before_date: null,
      best_before_duration: null,
      batch_number: "LOT123",
      mrp: 55.5,
      quantity: "500 ml",
      ingredients: null,
      other_information: null,
      expiry_status: "EXPIRING_SOON",
      ocr_confidence: 0.84,
      ocr_text: "Aavin Milk",
    },
  ],
};

test("shows backend-dated analysis and saves only after confirmation", async () => {
  const image = new File(["image"], "milk.png", { type: "image/png" });
  const onSave = vi.fn().mockResolvedValue({
    items: [],
    saved_count: 1,
    idempotent: false,
  });
  render(
    <ProductPreview
      analysis={analysis}
      image={image}
      preview="data:image/png;base64,abc"
      onSave={onSave}
      onCancel={vi.fn()}
      onComplete={vi.fn()}
    />,
  );

  expect(screen.getByText("Detected 1 physical product.")).toBeInTheDocument();
  expect(screen.getByText("Expiring soon")).toBeInTheDocument();
  expect(screen.getAllByText("Not detected").length).toBeGreaterThan(0);
  expect(onSave).not.toHaveBeenCalled();

  fireEvent.click(screen.getByRole("button", { name: "Edit Details" }));
  fireEvent.change(screen.getByLabelText("Product name"), {
    target: { value: "Aavin full cream milk" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Confirm & Save" }));

  expect(await screen.findByText("Products saved")).toBeInTheDocument();
  expect(onSave).toHaveBeenCalledWith(
    analysis.analysis_id,
    expect.arrayContaining([
      expect.objectContaining({
        product_name: "Aavin full cream milk",
        mfg_date: "2025-12-01",
      }),
    ]),
    image,
  );
});

test("blocks date conflicts before issuing a save request", async () => {
  const onSave = vi.fn();
  render(
    <ProductPreview
      analysis={analysis}
      image={new File(["image"], "milk.png", { type: "image/png" })}
      preview=""
      onSave={onSave}
      onCancel={vi.fn()}
      onComplete={vi.fn()}
    />,
  );

  fireEvent.click(screen.getByRole("button", { name: "Edit Details" }));
  fireEvent.change(screen.getByLabelText("Manufacturing date"), {
    target: { value: "2026-02-01" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Confirm & Save" }));

  expect(await screen.findByRole("alert")).toHaveTextContent(
    "Expiry or best-before dates cannot be earlier",
  );
  expect(onSave).not.toHaveBeenCalled();
});

test("shows OCR-only details without a physical count and saves only after confirmation", async () => {
  const image = new File(["image"], "tea.png", { type: "image/png" });
  const onSave = vi.fn().mockResolvedValue({
    items: [],
    saved_count: 1,
    idempotent: false,
  });
  const ocrAnalysis: ProductAnalysis = {
    ...analysis,
    status: "unavailable",
    product_count: null,
    message: "OCR-derived details require confirmation.",
    products: [
      {
        ...analysis.products[0],
        detected_label: null,
        detection_confidence: null,
        bounding_box: null,
        product_name: "3 ROSES TEA POWDER",
        brand: "3 ROSES",
        category: "food",
      },
    ],
  };
  render(
    <ProductPreview
      analysis={ocrAnalysis}
      image={image}
      preview="data:image/png;base64,abc"
      onSave={onSave}
      onCancel={vi.fn()}
      onComplete={vi.fn()}
    />,
  );

  expect(screen.getByRole("heading", { name: "OCR product details" })).toBeInTheDocument();
  expect(screen.getByText(/physical product count is unavailable/i)).toBeInTheDocument();
  expect(screen.queryByText(/Detected \d+ physical product/)).not.toBeInTheDocument();
  expect(onSave).not.toHaveBeenCalled();

  fireEvent.click(screen.getByRole("button", { name: "Edit Details" }));
  fireEvent.change(screen.getByLabelText("Brand"), {
    target: { value: "3 Roses" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Confirm & Save" }));

  expect(await screen.findByText("Products saved")).toBeInTheDocument();
  expect(onSave).toHaveBeenCalledWith(
    ocrAnalysis.analysis_id,
    expect.arrayContaining([
      expect.objectContaining({
        product_name: "3 ROSES TEA POWDER",
        brand: "3 Roses",
        category: "food",
      }),
    ]),
    image,
  );
});
