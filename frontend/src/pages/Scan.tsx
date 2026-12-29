import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";

import { ConfirmDates } from "../components/ConfirmDates";
import { DocumentScanner } from "../components/DocumentScanner";
import { ImageUpload } from "../components/ImageUpload";
import { ProductPreview } from "../components/ProductPreview";
import * as api from "../lib/api";
import { isImage, resizeImage } from "../lib/image";
import type {
  AnalyzeResult,
  ImportResult,
  ProductRecordInput,
  ProductSaveResult,
  ScanCreate,
} from "../types/scan";

export function Scan() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [preview, setPreview] = useState("");
  const [sourceImage, setSourceImage] = useState<File | null>(null);
  const [result, setResult] = useState<AnalyzeResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [scannerOpen, setScannerOpen] = useState(false);

  useEffect(() => () => URL.revokeObjectURL(preview), [preview]);

  async function handleFile(file: File) {
    setError("");
    setResult(null);
    setBusy(true);
    setSourceImage(isImage(file) ? file : null);
    setPreview(isImage(file) ? URL.createObjectURL(file) : "");
    try {
      const upload = isImage(file) ? await resizeImage(file) : file;
      setResult(await api.analyze(upload, file.name));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not analyze file");
    } finally {
      setBusy(false);
    }
  }

  async function handleScannedDocument(image: File, text: string) {
    setScannerOpen(false);
    setError("");
    setResult(null);
    setBusy(true);
    setSourceImage(image);
    setPreview(URL.createObjectURL(image));
    try {
      setResult(await api.analyze(image, image.name, text.trim() ? text : undefined));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not analyze the scanned document");
    } finally {
      setBusy(false);
    }
  }

  async function save(
    data: ScanCreate[],
    invoice_fingerprint: string,
  ): Promise<ImportResult> {
    const saved = await api.importScans(invoice_fingerprint, data);
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ["dashboard"] }),
      queryClient.invalidateQueries({ queryKey: ["scans"] }),
    ]);
    return saved;
  }

  async function saveProducts(
    analysisId: string,
    products: ProductRecordInput[],
    image: File,
  ): Promise<ProductSaveResult> {
    const saved = await api.confirmProducts(analysisId, products, image);
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ["dashboard"] }),
      queryClient.invalidateQueries({ queryKey: ["product-records"] }),
    ]);
    return saved;
  }

  function reset() {
    setPreview("");
    setSourceImage(null);
    setResult(null);
    setError("");
  }

  if (result) {
    if (
      result.product_analysis?.products.length
    ) {
      return (
        <ProductPreview
          analysis={result.product_analysis}
          image={sourceImage}
          preview={preview}
          onSave={saveProducts}
          onCancel={reset}
          onComplete={() => navigate("/history")}
        />
      );
    }
    return (
      <ConfirmDates
        result={result}
        preview={preview}
        onSave={save}
        onCancel={reset}
        onComplete={() => navigate("/history")}
      />
    );
  }

  return (
    <div className="mx-auto max-w-xl space-y-5">
      <h1 className="text-2xl font-semibold">Upload a document</h1>
      <p>Upload a file to read every listed item automatically.</p>
      {scannerOpen ? (
        <DocumentScanner
          onUseScan={handleScannedDocument}
          onCancel={() => setScannerOpen(false)}
        />
      ) : (
        <div className="flex flex-wrap gap-3">
          <ImageUpload onFile={handleFile} />
          <button
            type="button"
            onClick={() => {
              setError("");
              setScannerOpen(true);
            }}
            className="min-h-11 rounded-lg border border-primary px-4 text-primary"
          >
            Scan Document
          </button>
        </div>
      )}
      {busy && <p>Reading and analyzing file...</p>}
      {error && <p className="text-expired">{error}</p>}
    </div>
  );
}

