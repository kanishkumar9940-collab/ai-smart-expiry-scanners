import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { useLocation } from "react-router-dom";

import * as api from "../lib/api";
import type { Category, ProductRecord, ProductRecordUpdate } from "../types/scan";

interface Draft {
  product_name: string;
  brand: string;
  category: Category | "";
  mfg_date: string;
  packing_date: string;
  expiry_date: string;
  best_before_date: string;
  batch_number: string;
  mrp: string;
  quantity: string;
  ingredients: string;
  other_information: string;
}

function toDraft(product: ProductRecord): Draft {
  return {
    product_name: product.product_name,
    brand: product.brand || "",
    category: product.category || "",
    mfg_date: product.mfg_date || "",
    packing_date: product.packing_date || "",
    expiry_date: product.expiry_date || "",
    best_before_date: product.best_before_date || "",
    batch_number: product.batch_number || "",
    mrp: product.mrp === null ? "" : String(product.mrp),
    quantity: product.quantity || "",
    ingredients: product.ingredients || "",
    other_information: product.other_information || "",
  };
}

function display(value: string | null) {
  return value || "Not detected";
}

function ProductRecordCard({
  product,
  onUpdate,
  onDelete,
}: {
  product: ProductRecord;
  onUpdate: (id: string, changes: ProductRecordUpdate) => void;
  onDelete: (id: string) => void;
}) {
  const [editing, setEditing] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [draft, setDraft] = useState(() => toDraft(product));
  const [imageUrl, setImageUrl] = useState("");
  const [imageError, setImageError] = useState("");

  useEffect(() => {
    setDraft(toDraft(product));
  }, [product]);

  useEffect(() => {
    let active = true;
    let objectUrl = "";
    if (product.image_url) {
      api.fetchProductImage(product.id)
        .then((blob) => {
          objectUrl = URL.createObjectURL(blob);
          if (active) setImageUrl(objectUrl);
        })
        .catch((error: unknown) => {
          if (active) {
            setImageError(error instanceof Error ? error.message : "Could not load product image");
          }
        });
    }
    return () => {
      active = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [product.id, product.image_url]);

  function update(field: keyof Draft, value: string) {
    setDraft((current) => ({ ...current, [field]: value }));
  }

  function submit(event: React.FormEvent) {
    event.preventDefault();
    const changes: ProductRecordUpdate = {
      product_name: draft.product_name.trim(),
      brand: draft.brand.trim() || null,
      category: draft.category || null,
      mfg_date: draft.mfg_date || null,
      packing_date: draft.packing_date || null,
      expiry_date: draft.expiry_date || null,
      best_before_date: draft.best_before_date || null,
      batch_number: draft.batch_number.trim() || null,
      mrp: draft.mrp ? Number(draft.mrp) : null,
      quantity: draft.quantity.trim() || null,
      ingredients: draft.ingredients.trim() || null,
      other_information: draft.other_information.trim() || null,
    };
    onUpdate(product.id, changes);
    setEditing(false);
  }

  const fieldClass = "mt-1 min-h-10 w-full rounded border border-slate-300 px-3";

  return (
    <article
      id={`product-${product.id}`}
      tabIndex={-1}
      className="space-y-3 rounded-xl bg-white p-4 shadow-sm"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3 className="font-semibold">{product.product_name}</h3>
          <p className="text-sm text-slate-600">
            {display(product.brand)} · {display(product.category)}
          </p>
        </div>
        <span
          className={`rounded-full px-3 py-1 text-sm ${
            product.expiry_status === "EXPIRED"
              ? "bg-expired text-white"
              : product.expiry_status === "EXPIRING_SOON"
                ? "bg-soon text-white"
                : product.expiry_status === "VALID"
                  ? "bg-success text-white"
                  : "bg-unknown text-white"
          }`}
        >
          {product.expiry_status.replaceAll("_", " ")}
        </span>
      </div>
      {imageUrl && (
        <img src={imageUrl} alt={`${product.product_name} package`} className="max-h-64 object-contain" />
      )}
      {imageError && <p className="text-sm text-soon">{imageError}</p>}
      {editing ? (
        <form onSubmit={submit} className="grid gap-3 sm:grid-cols-2">
          <label>
            Product name
            <input required value={draft.product_name} onChange={(event) => update("product_name", event.target.value)} className={fieldClass} />
          </label>
          <label>
            Brand
            <input value={draft.brand} onChange={(event) => update("brand", event.target.value)} className={fieldClass} />
          </label>
          <label>
            Category
            <select value={draft.category} onChange={(event) => update("category", event.target.value)} className={fieldClass}>
              <option value="">Not detected</option>
              <option value="food">Food</option>
              <option value="medicine">Medicine</option>
              <option value="cosmetic">Cosmetic</option>
              <option value="other">Other</option>
            </select>
          </label>
          <label>
            Batch number
            <input value={draft.batch_number} onChange={(event) => update("batch_number", event.target.value)} className={fieldClass} />
          </label>
          <label>
            Manufacturing date
            <input type="date" value={draft.mfg_date} onChange={(event) => update("mfg_date", event.target.value)} className={fieldClass} />
          </label>
          <label>
            Packing date
            <input type="date" value={draft.packing_date} onChange={(event) => update("packing_date", event.target.value)} className={fieldClass} />
          </label>
          <label>
            Expiry date
            <input type="date" value={draft.expiry_date} onChange={(event) => update("expiry_date", event.target.value)} className={fieldClass} />
          </label>
          <label>
            Best-before date
            <input type="date" value={draft.best_before_date} onChange={(event) => update("best_before_date", event.target.value)} className={fieldClass} />
          </label>
          <label>
            MRP
            <input type="number" min="0" step="0.01" value={draft.mrp} onChange={(event) => update("mrp", event.target.value)} className={fieldClass} />
          </label>
          <label>
            Net weight / quantity
            <input value={draft.quantity} onChange={(event) => update("quantity", event.target.value)} className={fieldClass} />
          </label>
          <label className="sm:col-span-2">
            Ingredients
            <textarea value={draft.ingredients} onChange={(event) => update("ingredients", event.target.value)} className="mt-1 w-full rounded border border-slate-300 px-3 py-2" />
          </label>
          <label className="sm:col-span-2">
            Other information
            <textarea value={draft.other_information} onChange={(event) => update("other_information", event.target.value)} className="mt-1 w-full rounded border border-slate-300 px-3 py-2" />
          </label>
          <div className="flex gap-2 sm:col-span-2">
            <button type="submit" className="min-h-10 rounded bg-primary px-4 text-white">Save changes</button>
            <button type="button" onClick={() => { setDraft(toDraft(product)); setEditing(false); }} className="min-h-10 px-4">Cancel edit</button>
          </div>
        </form>
      ) : (
        <dl className="grid gap-x-4 gap-y-2 text-sm sm:grid-cols-2">
          <div><dt className="font-medium">Manufactured</dt><dd>{display(product.mfg_date)}</dd></div>
          <div><dt className="font-medium">Packed</dt><dd>{display(product.packing_date)}</dd></div>
          <div><dt className="font-medium">Expiry</dt><dd>{display(product.expiry_date || product.best_before_date)}</dd></div>
          <div><dt className="font-medium">Batch</dt><dd>{display(product.batch_number)}</dd></div>
          <div><dt className="font-medium">MRP</dt><dd>{product.mrp === null ? "Not detected" : product.mrp.toFixed(2)}</dd></div>
          <div><dt className="font-medium">Quantity</dt><dd>{display(product.quantity)}</dd></div>
          <div><dt className="font-medium">OCR confidence</dt><dd>{product.ocr_confidence === null ? "Not available" : `${Math.round(product.ocr_confidence * 100)}%`}</dd></div>
          <div><dt className="font-medium">Ingredients</dt><dd>{display(product.ingredients)}</dd></div>
        </dl>
      )}
      {!editing && (
        <div className="flex flex-wrap gap-2">
          <button type="button" onClick={() => setEditing(true)} className="min-h-10 rounded border border-primary px-4 text-primary">Edit</button>
          {confirmDelete ? (
            <>
              <button type="button" onClick={() => onDelete(product.id)} className="min-h-10 rounded bg-expired px-4 text-white">Confirm delete</button>
              <button type="button" onClick={() => setConfirmDelete(false)} className="min-h-10 px-4">Keep product</button>
            </>
          ) : (
            <button type="button" onClick={() => setConfirmDelete(true)} className="min-h-10 px-4 text-expired">Delete</button>
          )}
        </div>
      )}
    </article>
  );
}

export function ProductRecords() {
  const queryClient = useQueryClient();
  const location = useLocation();
  const query = useQuery({ queryKey: ["product-records"], queryFn: api.listProducts });
  const update = useMutation({
    mutationFn: ({ id, changes }: { id: string; changes: ProductRecordUpdate }) =>
      api.updateProduct(id, changes),
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["product-records"] }),
        queryClient.invalidateQueries({ queryKey: ["dashboard"] }),
      ]);
    },
  });
  const deletion = useMutation({
    mutationFn: api.deleteProduct,
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["product-records"] }),
        queryClient.invalidateQueries({ queryKey: ["dashboard"] }),
      ]);
    },
  });

  useEffect(() => {
    if (!location.hash || !query.data) return;
    const productCard = document.getElementById(location.hash.slice(1));
    productCard?.scrollIntoView({ behavior: "smooth", block: "center" });
    productCard?.focus({ preventScroll: true });
  }, [location.hash, query.data]);

  return (
    <section className="space-y-4">
      <h2 className="text-xl font-semibold">Saved product details</h2>
      {query.isLoading && <p>Loading saved products...</p>}
      {query.isError && <p className="text-expired">{query.error.message}</p>}
      {update.isError && <p className="text-expired">{update.error.message}</p>}
      {deletion.isError && <p className="text-expired">{deletion.error.message}</p>}
      {query.data?.items.length === 0 && (
        <p className="rounded bg-white p-4">No product details have been saved yet.</p>
      )}
      {query.data?.items.map((product) => (
        <ProductRecordCard
          key={product.id}
          product={product}
          onUpdate={(id, changes) => update.mutate({ id, changes })}
          onDelete={(id) => deletion.mutate(id)}
        />
      ))}
    </section>
  );
}
