import { useState } from "react";

import type { AnalyzeResult, ImportResult, ScanCreate } from "../types/scan";

interface Props {
  result: AnalyzeResult;
  preview: string;
  onSave: (data: ScanCreate[], fingerprint: string) => Promise<ImportResult>;
  onCancel: () => void;
  onComplete: () => void;
}

export function ConfirmDates({ result, preview, onSave, onCancel, onComplete }: Props) {
  const [items, setItems] = useState(
    result.items.map((item) => ({
      product_name: item.product_name,
      batch_number: item.batch_number || "",
      quantity: item.quantity?.toString() || "",
      category: item.category,
      mfg_date: item.mfg_date || "",
      expiry_date: item.expiry_date || "",
      date_source: item.source || ("manual" as const),
      ocr_text: item.raw_text || null,
      needs_correction: item.needs_correction,
    })),
  );
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [importResult, setImportResult] = useState<ImportResult | null>(null);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setSaving(true);
    setError("");
    const invalidDateOrder = items.find(
      (item) => item.mfg_date && item.expiry_date && item.expiry_date < item.mfg_date,
    );
    if (invalidDateOrder) {
      setError("Expiry date cannot be before manufacturing date.");
      setSaving(false);
      return;
    }
    try {
      const saved = await onSave(
        items.map((item) => ({
          product_name: item.product_name,
          batch_number: item.batch_number || null,
          quantity: item.quantity ? Number(item.quantity) : null,
          category: item.category,
          mfg_date: item.mfg_date || null,
          expiry_date: item.expiry_date,
          date_source: item.date_source,
          ocr_text: item.ocr_text,
        })),
        result.invoice_fingerprint,
      );
      setImportResult(saved);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save");
    } finally {
      setSaving(false);
    }
  }

  function update(index: number, field: keyof (typeof items)[number], value: string) {
    setItems((current) =>
      current.map((item, itemIndex) => {
        if (itemIndex !== index) return item;
        const updated = { ...item, [field]: value };
        if (field === "expiry_date" && value) {
          updated.needs_correction = false;
        }
        return updated;
      }),
    );
  }

  if (importResult) {
    return (
      <section className="mx-auto max-w-xl space-y-4" aria-live="polite">
        <h2 className="text-xl font-semibold">Import results</h2>
        {importResult.inserted + importResult.updated + importResult.unchanged > 0 && (
          <p role="status">
            {importResult.idempotent
              ? "This invoice was already saved; no duplicate products were added."
              : "Confirmed scan details saved successfully."}
          </p>
        )}
        {importResult.rejected > 0 && (
          <p role="alert" className="text-expired">
            {importResult.rejected} item{importResult.rejected === 1 ? " was" : "s were"} not saved.
          </p>
        )}
        {importResult.idempotent && (
          <p>This invoice was already imported. No additional medicines were saved.</p>
        )}
        <dl className="grid grid-cols-2 gap-3">
          <div><dt>Inserted</dt><dd>{importResult.inserted}</dd></div>
          <div><dt>Updated</dt><dd>{importResult.updated}</dd></div>
          <div><dt>Unchanged</dt><dd>{importResult.unchanged}</dd></div>
          <div><dt>Rejected</dt><dd>{importResult.rejected}</dd></div>
        </dl>
        {importResult.rejected_items.length > 0 && (
          <ul className="list-inside list-disc text-expired">
            {importResult.rejected_items.map((item) => (
              <li key={item.index}>Item {item.index + 1}: {item.reason}</li>
            ))}
          </ul>
        )}
        <button
          type="button"
          onClick={onComplete}
          className="min-h-11 rounded-lg bg-primary px-5 text-white"
        >
          View inventory history
        </button>
      </section>
    );
  }

  return (
    <div className="space-y-6">
      {result.physical_detection && (
        <section className="space-y-2 rounded-xl border bg-white p-4" aria-live="polite">
          <h2 className="font-semibold">Physical product detection</h2>
          {result.physical_detection.status === "complete" ? (
            <>
              <p>
                Detected {result.physical_detection.product_count} physical product
                {result.physical_detection.product_count === 1 ? "" : "s"}.
              </p>
              {result.physical_detection.products.length > 0 && (
                <ul className="list-inside list-disc text-sm text-slate-600">
                  {result.physical_detection.products.map((product, index) => (
                    <li key={`${product.label}-${index}`}>
                      {product.label} ({Math.round(product.confidence * 100)}% confidence)
                    </li>
                  ))}
                </ul>
              )}
            </>
          ) : (
            <p className="text-sm text-soon">
              Physical product detection is unavailable. OCR items below are not a physical
              product count. {result.physical_detection.message}
            </p>
          )}
        </section>
      )}
      {preview && (
        <img src={preview} alt="Package to confirm" className="max-h-96 w-full object-contain" />
      )}
      <form onSubmit={submit} className="space-y-5">
        <h2 className="text-xl font-semibold">Confirm printed dates</h2>
        <p className="text-sm text-slate-600">
          Check the pack before saving. If the date is unclear, enter it manually.
        </p>
        {items.map((item, index) => (
          <fieldset key={index} className="space-y-3 rounded-xl border bg-white p-4">
            <legend className="px-2 font-semibold">Item {index + 1}</legend>
            <label className="block">
              Product name
              <input
                required
                value={item.product_name}
                onChange={(event) => update(index, "product_name", event.target.value)}
                className="mt-1 min-h-11 w-full rounded border px-3"
              />
            </label>
            <label className="block">
              Batch number
              <input
                value={item.batch_number}
                onChange={(event) => update(index, "batch_number", event.target.value)}
                className="mt-1 min-h-11 w-full rounded border px-3"
              />
            </label>
            <label className="block">
              Quantity
              <input
                type="number"
                min="1"
                value={item.quantity}
                onChange={(event) => update(index, "quantity", event.target.value)}
                className="mt-1 min-h-11 w-full rounded border px-3"
              />
            </label>
            <label className="block">
              Category
              <select
                value={item.category}
                onChange={(event) => update(index, "category", event.target.value)}
                className="mt-1 min-h-11 w-full rounded border px-3"
              >
                <option value="food">Food</option>
                <option value="medicine">Medicine</option>
                <option value="cosmetic">Cosmetic</option>
                <option value="other">Other</option>
              </select>
            </label>
            <label className="block">
              Manufacturing date
              <input
                type="date"
                value={item.mfg_date}
                onChange={(event) => update(index, "mfg_date", event.target.value)}
                className="mt-1 min-h-11 w-full rounded border px-3"
              />
            </label>
            <label className="block">
              Expiry date
              <input
                required
                type="date"
                value={item.expiry_date}
                onChange={(event) => update(index, "expiry_date", event.target.value)}
                className="mt-1 min-h-11 w-full rounded border px-3"
              />
            </label>
            {item.needs_correction && (
              <p className="text-sm text-soon">
                The expiry date is missing or unclear. Check the invoice and enter it.
              </p>
            )}
            {item.category === "medicine" && (
              <p className="text-sm text-slate-600">
                Check the pack and ask a pharmacist if unsure.
              </p>
            )}
          </fieldset>
        ))}
        {error && <p className="text-expired">{error}</p>}
        <div className="flex gap-3">
          <button
            type="submit"
            disabled={saving}
            className="min-h-11 rounded-lg bg-primary px-5 text-white disabled:opacity-60"
          >
            {saving ? "Saving..." : `Save ${items.length} item${items.length === 1 ? "" : "s"}`}
          </button>
          <button type="button" onClick={onCancel} className="min-h-11 px-5">
            Cancel
          </button>
        </div>
      </form>
    </div>
  );
}

