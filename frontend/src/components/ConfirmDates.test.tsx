import { fireEvent, render, screen, within } from "@testing-library/react";
import { expect, test, vi } from "vitest";

import { ConfirmDates } from "./ConfirmDates";

test("allows editing and saving a detected item", async () => {
  const onSave = vi.fn().mockResolvedValue({
    inserted: 1,
    updated: 0,
    unchanged: 0,
    rejected: 0,
    rejected_items: [],
    idempotent: false,
  });
  render(
    <ConfirmDates
      result={{
        product_name: "Milk",
        batch_number: "BATCH1",
        quantity: 10,
        category: "medicine",
        mfg_date: "2026-01-01",
        expiry_date: "2027-01-01",
        source: "printed",
        status: "NOT_EXPIRED",
        raw_text: "Milk MFG 01/01/2026 EXP 01/01/2027",
        needs_confirmation: true,
        needs_correction: false,
        invoice_fingerprint: "a".repeat(64),
        items: [
          {
            product_name: "Milk",
            batch_number: "BATCH1",
            quantity: 10,
            category: "medicine",
            mfg_date: "2026-01-01",
            expiry_date: "2027-01-01",
            source: "printed",
            status: "NOT_EXPIRED",
            raw_text: "Milk MFG 01/01/2026 EXP 01/01/2027",
            needs_confirmation: true,
            needs_correction: false,
          },
        ],
      }}
      preview=""
      onSave={onSave}
      onCancel={() => undefined}
      onComplete={() => undefined}
    />,
  );

  fireEvent.change(screen.getByLabelText("Product name"), {
    target: { value: "Fresh Milk" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Save 1 item" }));

  expect(onSave).toHaveBeenCalledWith([
    expect.objectContaining({
      product_name: "Fresh Milk",
      expiry_date: "2027-01-01",
    }),
  ], "a".repeat(64));
  expect(await screen.findByText("Import results")).toBeInTheDocument();
});

test("shows every detected medicine in a separate confirmation card", () => {
  const items = Array.from({ length: 5 }, (_, index) => ({
    product_name: `Medicine ${index + 1}`,
    batch_number: `B${index + 1}`,
    quantity: index + 1,
    category: "medicine" as const,
    mfg_date: "2026-01-01",
    expiry_date: "2027-01-01",
    source: "printed" as const,
    status: "NOT_EXPIRED" as const,
    raw_text: `Medicine ${index + 1}`,
    needs_confirmation: true,
    needs_correction: false,
  }));

  const { container } = render(
    <ConfirmDates
      result={{
        ...items[0],
        items,
        invoice_fingerprint: "a".repeat(64),
      }}
      preview=""
      onSave={vi.fn().mockResolvedValue({
        inserted: 5,
        updated: 0,
        unchanged: 0,
        rejected: 0,
        rejected_items: [],
        idempotent: false,
      })}
      onCancel={() => undefined}
      onComplete={() => undefined}
    />,
  );

  const view = within(container);
  expect(view.getAllByRole("group")).toHaveLength(5);
  expect(view.getAllByLabelText("Product name")).toHaveLength(5);
  expect(view.getAllByLabelText("Batch number")).toHaveLength(5);
  expect(view.getAllByLabelText("Quantity")).toHaveLength(5);
});

test("clears the correction warning after an expiry date is entered", () => {
  render(
    <ConfirmDates
      result={{
        product_name: "Medicine",
        batch_number: "B1",
        quantity: 10,
        category: "medicine",
        mfg_date: "2026-01-01",
        expiry_date: null,
        source: null,
        status: "UNKNOWN",
        raw_text: "Medicine B1",
        needs_confirmation: true,
        needs_correction: true,
        invoice_fingerprint: "a".repeat(64),
        items: [
          {
            product_name: "Medicine",
            batch_number: "B1",
            quantity: 10,
            category: "medicine",
            mfg_date: "2026-01-01",
            expiry_date: null,
            source: null,
            status: "UNKNOWN",
            raw_text: "Medicine B1",
            needs_confirmation: true,
            needs_correction: true,
          },
        ],
      }}
      preview=""
      onSave={vi.fn().mockResolvedValue({
        inserted: 1,
        updated: 0,
        unchanged: 0,
        rejected: 0,
        rejected_items: [],
        idempotent: false,
      })}
      onCancel={() => undefined}
      onComplete={() => undefined}
    />,
  );

  expect(screen.getByText(/expiry date is missing or unclear/i)).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText("Expiry date"), {
    target: { value: "2027-01-01" },
  });
  expect(screen.queryByText(/expiry date is missing or unclear/i)).not.toBeInTheDocument();
});

test("clearly reports rejected import rows instead of implying full success", async () => {
  render(
    <ConfirmDates
      result={{
        product_name: "Medicine",
        batch_number: null,
        quantity: null,
        category: "medicine",
        mfg_date: null,
        expiry_date: "2027-01-01",
        source: "printed",
        status: "NOT_EXPIRED",
        raw_text: "Medicine EXP 01/01/2027",
        needs_confirmation: true,
        needs_correction: false,
        invoice_fingerprint: "a".repeat(64),
        items: [{
          product_name: "Medicine",
          batch_number: null,
          quantity: null,
          category: "medicine",
          mfg_date: null,
          expiry_date: "2027-01-01",
          source: "printed",
          status: "NOT_EXPIRED",
          raw_text: "Medicine EXP 01/01/2027",
          needs_confirmation: true,
          needs_correction: false,
        }],
      }}
      preview=""
      onSave={vi.fn().mockResolvedValue({
        inserted: 0,
        updated: 0,
        unchanged: 0,
        rejected: 1,
        rejected_items: [{ index: 0, reason: "Expiry date is required" }],
        idempotent: false,
      })}
      onCancel={() => undefined}
      onComplete={() => undefined}
    />,
  );

  fireEvent.click(screen.getByRole("button", { name: "Save 1 item" }));

  expect(await screen.findByRole("alert")).toHaveTextContent("1 item was not saved");
  expect(screen.getByText("Item 1: Expiry date is required")).toBeInTheDocument();
  expect(screen.getByText("1", { selector: "dd" })).toBeInTheDocument();
});

