import { useState } from "react";

import type {
  Category,
  ProductAnalysis,
  ProductExpiryStatus,
  ProductRecordInput,
  ProductPreview as ProductPreviewItem,
  ProductSaveResult,
} from "../types/scan";

interface Props {
  analysis: ProductAnalysis;
  image: File | null;
  preview: string;
  onSave: (
    analysisId: string,
    products: ProductRecordInput[],
    image: File,
  ) => Promise<ProductSaveResult>;
  onCancel: () => void;
  onComplete: () => void;
}

interface Draft {
  product_index: number;
  detected_label: string | null;
  detection_confidence: number | null;
  product_name: string;
  brand: string;
  category: Category | "";
  mfg_date: string;
  packing_date: string;
  expiry_date: string;
  best_before_date: string;
  best_before_duration: string;
  batch_number: string;
  mrp: string;
  quantity: string;
  ingredients: string;
  other_information: string;
  ocr_confidence: number | null;
  ocr_text: string;
}

function toDraft(item: ProductPreviewItem): Draft {
  return {
    product_index: item.product_index,
    detected_label: item.detected_label,
    detection_confidence: item.detection_confidence,
    product_name: item.product_name || "",
    brand: item.brand || "",
    category: item.category || "",
    mfg_date: item.mfg_date || "",
    packing_date: item.packing_date || "",
    expiry_date: item.expiry_date || "",
    best_before_date: item.best_before_date || "",
    best_before_duration: item.best_before_duration || "",
    batch_number: item.batch_number || "",
    mrp: item.mrp === null ? "" : String(item.mrp),
    quantity: item.quantity || "",
    ingredients: item.ingredients || "",
    other_information: item.other_information || "",
    ocr_confidence: item.ocr_confidence,
    ocr_text: item.ocr_text,
  };
}

function expiryStatus(
  item: Draft,
  threshold: number,
  asOfDate: string,
): ProductExpiryStatus {
  const dateValue = item.expiry_date || item.best_before_date;
  if (!dateValue) return "UNKNOWN";
  const [year, month, day] = dateValue.split("-").map(Number);
  const expiryDay = Date.UTC(year, month - 1, day) / 86_400_000;
  const [asOfYear, asOfMonth, asOfDay] = asOfDate.split("-").map(Number);
  const asOfDayNumber = Date.UTC(asOfYear, asOfMonth - 1, asOfDay) / 86_400_000;
  const remaining = expiryDay - asOfDayNumber;
  if (remaining < 0) return "EXPIRED";
  return remaining <= threshold ? "EXPIRING_SOON" : "VALID";
}

const statusLabels: Record<ProductExpiryStatus, string> = {
  EXPIRED: "Expired",
  EXPIRING_SOON: "Expiring soon",
  VALID: "Valid",
  UNKNOWN: "Unknown",
};

function fieldClass(value: string) {
  return `mt-1 min-h-11 w-full rounded border px-3 ${
    value ? "border-slate-300 bg-white" : "border-amber-400 bg-amber-50"
  }`;
}

export function ProductPreview({
  analysis,
  image,
  preview,
  onSave,
  onCancel,
  onComplete,
}: Props) {
  const [items, setItems] = useState(analysis.products.map(toDraft));
  const [editing, setEditing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState<ProductSaveResult | null>(null);

  function update(index: number, field: keyof Draft, value: string) {
    setItems((current) =>
      current.map((item, itemIndex) =>
        itemIndex === index ? { ...item, [field]: value } : item,
      ),
    );
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setError("");
    if (!image) {
      setError("The scanned image is unavailable. Upload the image again before saving.");
      return;
    }
    if (items.some((item) => !item.product_name.trim())) {
      setError("Enter a product name for every detected product before saving.");
      setEditing(true);
      return;
    }
    if (items.some((item) => item.mrp && (!Number.isFinite(Number(item.mrp)) || Number(item.mrp) < 0))) {
      setError("Enter a valid non-negative price for every product.");
      setEditing(true);
      return;
    }
    if (items.some((item) => {
      const finalDate = item.expiry_date || item.best_before_date;
      return Boolean(
        finalDate &&
        ((item.mfg_date && finalDate < item.mfg_date) ||
          (item.packing_date && finalDate < item.packing_date)),
      );
    })) {
      setError("Expiry or best-before dates cannot be earlier than manufacturing or packing dates.");
      setEditing(true);
      return;
    }
    setSaving(true);
    try {
      const products: ProductRecordInput[] = items.map((item) => ({
        product_index: item.product_index,
        detected_label: item.detected_label,
        detection_confidence: item.detection_confidence,
        product_name: item.product_name.trim(),
        brand: item.brand.trim() || null,
        category: item.category || null,
        mfg_date: item.mfg_date || null,
        packing_date: item.packing_date || null,
        expiry_date: item.expiry_date || null,
        best_before_date: item.best_before_date || null,
        best_before_duration: item.best_before_duration.trim() || null,
        batch_number: item.batch_number.trim() || null,
        mrp: item.mrp ? Number(item.mrp) : null,
        quantity: item.quantity.trim() || null,
        ingredients: item.ingredients.trim() || null,
        other_information: item.other_information.trim() || null,
        ocr_confidence: item.ocr_confidence,
        ocr_text: item.ocr_text,
      }));
      setSaved(await onSave(analysis.analysis_id, products, image));
    } catch (saveError) {
      setError(saveError instanceof Error ? saveError.message : "Could not save products");
    } finally {
      setSaving(false);
    }
  }

  if (saved) {
    return (
      <section className="mx-auto max-w-3xl space-y-4 rounded-xl bg-white p-5" aria-live="polite">
        <h2 className="text-xl font-semibold">Products saved</h2>
        <p>
          {saved.idempotent
            ? "This analysis was already saved; no duplicate products were added."
            : `${saved.saved_count} product${saved.saved_count === 1 ? "" : "s"} saved.`}
        </p>
        <button
          type="button"
          onClick={onComplete}
          className="min-h-11 rounded-lg bg-primary px-5 text-white"
        >
          View saved products
        </button>
      </section>
    );
  }

  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <section className="space-y-2 rounded-xl border bg-white p-4" aria-live="polite">
        <h2 className="text-xl font-semibold">
          {analysis.status === "complete" ? "Product analysis preview" : "OCR product details"}
        </h2>
        {analysis.status === "complete" && analysis.product_count !== null ? (
          <p>
            Detected {analysis.product_count} physical product
            {analysis.product_count === 1 ? "" : "s"}.
          </p>
        ) : (
          <p>Physical product count is unavailable; OCR details below are a review candidate.</p>
        )}
        {analysis.message && (
          <p role="status" className="text-soon">{analysis.message}</p>
        )}
        {preview && (
          <img
            src={preview}
            alt="Uploaded product image"
            className="max-h-96 w-full rounded object-contain"
          />
        )}
      </section>
      <form onSubmit={submit} className="space-y-5">
        {items.map((item, index) => {
          const currentStatus = expiryStatus(
            item,
            analysis.expiring_soon_days,
            analysis.as_of_date,
          );
          return (
            <fieldset key={item.product_index} className="space-y-3 rounded-xl border bg-white p-4">
              <legend className="px-2 font-semibold">
                {analysis.status === "complete" ? `Product ${index + 1}` : "OCR-derived details"}
              </legend>
              {item.detected_label && (
                <p className="text-sm text-slate-600">
                  Detected as {item.detected_label}
                  {item.detection_confidence !== null &&
                    ` · ${Math.round(item.detection_confidence * 100)}% detector confidence`}
                  {item.ocr_confidence !== null &&
                    ` · ${Math.round(item.ocr_confidence * 100)}% OCR confidence`}
                </p>
              )}
              <div className="grid gap-3 sm:grid-cols-2">
                <label className="block">
                  Product name
                  <input
                    maxLength={200}
                    value={item.product_name}
                    readOnly={!editing}
                    placeholder="Not detected"
                    onChange={(event) => update(index, "product_name", event.target.value)}
                    className={fieldClass(item.product_name)}
                  />
                </label>
                <label className="block">
                  Brand
                  <input
                    value={item.brand}
                    readOnly={!editing}
                    placeholder="Not detected"
                    onChange={(event) => update(index, "brand", event.target.value)}
                    className={fieldClass(item.brand)}
                  />
                </label>
                <label className="block">
                  Category
                  <select
                    value={item.category}
                    disabled={!editing}
                    onChange={(event) => update(index, "category", event.target.value)}
                    className={fieldClass(item.category)}
                  >
                    <option value="">Not detected</option>
                    <option value="food">Food</option>
                    <option value="medicine">Medicine</option>
                    <option value="cosmetic">Cosmetic</option>
                    <option value="other">Other</option>
                  </select>
                </label>
                <label className="block">
                  Batch number
                  <input
                    value={item.batch_number}
                    readOnly={!editing}
                    placeholder="Not detected"
                    onChange={(event) => update(index, "batch_number", event.target.value)}
                    className={fieldClass(item.batch_number)}
                  />
                </label>
                <label className="block">
                  Manufacturing date
                  <input
                    type="date"
                    value={item.mfg_date}
                    disabled={!editing}
                    onChange={(event) => update(index, "mfg_date", event.target.value)}
                    className={fieldClass(item.mfg_date)}
                  />
                  {!item.mfg_date && <span className="text-sm text-soon">Not detected</span>}
                </label>
                <label className="block">
                  Packing date
                  <input
                    type="date"
                    value={item.packing_date}
                    disabled={!editing}
                    onChange={(event) => update(index, "packing_date", event.target.value)}
                    className={fieldClass(item.packing_date)}
                  />
                  {!item.packing_date && <span className="text-sm text-soon">Not detected</span>}
                </label>
                <label className="block">
                  Expiry date
                  <input
                    type="date"
                    value={item.expiry_date}
                    disabled={!editing}
                    onChange={(event) => update(index, "expiry_date", event.target.value)}
                    className={fieldClass(item.expiry_date)}
                  />
                  {!item.expiry_date && <span className="text-sm text-soon">Not detected</span>}
                </label>
                <label className="block">
                  Best-before date
                  <input
                    type="date"
                    value={item.best_before_date}
                    disabled={!editing}
                    onChange={(event) => update(index, "best_before_date", event.target.value)}
                    className={fieldClass(item.best_before_date)}
                  />
                  {!item.best_before_date && <span className="text-sm text-soon">Not detected</span>}
                </label>
                <label className="block">
                  Best-before duration
                  <input
                    value={item.best_before_duration}
                    readOnly={!editing}
                    placeholder="Not detected"
                    onChange={(event) => update(index, "best_before_duration", event.target.value)}
                    className={fieldClass(item.best_before_duration)}
                  />
                </label>
                <label className="block">
                  MRP
                  <input
                    type="number"
                    min="0"
                    step="0.01"
                    value={item.mrp}
                    readOnly={!editing}
                    placeholder="Not detected"
                    onChange={(event) => update(index, "mrp", event.target.value)}
                    className={fieldClass(item.mrp)}
                  />
                </label>
                <label className="block">
                  Net weight / quantity
                  <input
                    value={item.quantity}
                    readOnly={!editing}
                    placeholder="Not detected"
                    onChange={(event) => update(index, "quantity", event.target.value)}
                    className={fieldClass(item.quantity)}
                  />
                </label>
                <div>
                  <span className="block">Expiry status</span>
                  <span
                    className={`mt-1 inline-flex rounded-full px-3 py-1 text-sm ${
                      currentStatus === "EXPIRED"
                        ? "bg-expired text-white"
                        : currentStatus === "EXPIRING_SOON"
                          ? "bg-soon text-white"
                          : currentStatus === "VALID"
                            ? "bg-success text-white"
                            : "bg-unknown text-white"
                    }`}
                  >
                    {statusLabels[currentStatus]}
                  </span>
                </div>
              </div>
              <label className="block">
                Ingredients
                <textarea
                  value={item.ingredients}
                  readOnly={!editing}
                  placeholder="Not detected"
                  onChange={(event) => update(index, "ingredients", event.target.value)}
                  className={`mt-1 w-full rounded border px-3 py-2 ${
                    item.ingredients ? "border-slate-300" : "border-amber-400 bg-amber-50"
                  }`}
                />
              </label>
              <label className="block">
                Other information
                <textarea
                  value={item.other_information}
                  readOnly={!editing}
                  placeholder="Not detected"
                  onChange={(event) => update(index, "other_information", event.target.value)}
                  className={`mt-1 w-full rounded border px-3 py-2 ${
                    item.other_information ? "border-slate-300" : "border-amber-400 bg-amber-50"
                  }`}
                />
              </label>
              {item.ocr_confidence !== null && item.ocr_confidence < 0.65 && (
                <p className="text-sm text-soon">
                  OCR confidence is low. Review the extracted values against the package.
                </p>
              )}
              {(!item.mfg_date || !(item.expiry_date || item.best_before_date)) && (
                <p className="text-sm text-soon">
                  One or more dates were not detected. They will remain empty unless you enter them.
                </p>
              )}
            </fieldset>
          );
        })}
        {error && <p role="alert" className="text-expired">{error}</p>}
        <div className="flex flex-wrap gap-3">
          <button
            type="button"
            onClick={() => setEditing((current) => !current)}
            className="min-h-11 rounded-lg border border-primary px-5 text-primary"
          >
            Edit Details
          </button>
          <button
            type="submit"
            disabled={saving}
            className="min-h-11 rounded-lg bg-primary px-5 text-white disabled:opacity-60"
          >
            {saving ? "Saving..." : "Confirm & Save"}
          </button>
          <button type="button" onClick={onCancel} className="min-h-11 px-5">
            Cancel
          </button>
        </div>
      </form>
    </div>
  );
}
