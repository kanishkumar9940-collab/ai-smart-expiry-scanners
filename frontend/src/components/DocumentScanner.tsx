import { useEffect, useRef, useState } from "react";
import Cropper, { type Area } from "react-easy-crop";
import "react-easy-crop/react-easy-crop.css";

import * as api from "../lib/api";

interface Props {
  onUseScan: (image: File, text: string) => Promise<void>;
  onCancel: () => void;
}

type Stage = "camera" | "edit" | "preview";

export function DocumentScanner({ onUseScan, onCancel }: Props) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const objectUrlsRef = useRef<string[]>([]);
  const [stage, setStage] = useState<Stage>("camera");
  const [imageUrl, setImageUrl] = useState("");
  const [previewUrl, setPreviewUrl] = useState("");
  const [imageFile, setImageFile] = useState<File | null>(null);
  const [aspect, setAspect] = useState(1);
  const [crop, setCrop] = useState({ x: 0, y: 0 });
  const [zoom, setZoom] = useState(1);
  const [cropArea, setCropArea] = useState<Area | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [detected, setDetected] = useState(false);

  useEffect(() => {
    let cancelled = false;
    if (!navigator.mediaDevices?.getUserMedia) {
      setError("Camera access is not available in this browser.");
      return;
    }

    navigator.mediaDevices
      .getUserMedia({ audio: false, video: { facingMode: { ideal: "environment" } } })
      .then((stream) => {
        if (cancelled) {
          stream.getTracks().forEach((track) => track.stop());
          return;
        }
        streamRef.current = stream;
        if (videoRef.current) videoRef.current.srcObject = stream;
      })
      .catch(() => setError("Allow camera access, or close this window and try again."));

    return () => {
      cancelled = true;
      streamRef.current?.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
      objectUrlsRef.current.forEach((url) => URL.revokeObjectURL(url));
    };
  }, []);

  async function prepareImage(file: File) {
    setBusy(true);
    setError("");
    try {
      const processed = await api.processDocumentImage(file);
      const nextUrl = URL.createObjectURL(processed.image);
      objectUrlsRef.current.push(nextUrl);
      const bitmap = await createImageBitmap(processed.image);
      setAspect(bitmap.width / bitmap.height);
      bitmap.close();
      setDetected(processed.detected);
      setImageUrl(nextUrl);
      setCrop({ x: 0, y: 0 });
      setZoom(1);
      setStage("edit");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not process the selected image.");
    } finally {
      setBusy(false);
    }
  }

  async function capture() {
    const video = videoRef.current;
    if (!video?.videoWidth || !video.videoHeight) {
      setError("The camera is not ready yet.");
      return;
    }
    try {
      const scale = Math.min(1, 2000 / Math.max(video.videoWidth, video.videoHeight));
      const canvas = document.createElement("canvas");
      canvas.width = Math.round(video.videoWidth * scale);
      canvas.height = Math.round(video.videoHeight * scale);
      const context = canvas.getContext("2d");
      if (!context) throw new Error("Image processing is unavailable.");
      context.drawImage(video, 0, 0, canvas.width, canvas.height);
      const captured = await canvasToBlob(canvas);
      await prepareImage(
        new File([captured], "camera-capture.jpg", { type: "image/jpeg" }),
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not process the captured image.");
    }
  }

  async function rotate(degrees: number) {
    if (!imageUrl) return;
    setBusy(true);
    setError("");
    try {
      const bitmap = await createImageBitmap(await (await fetch(imageUrl)).blob());
      const canvas = document.createElement("canvas");
      const sideways = Math.abs(degrees) === 90;
      canvas.width = sideways ? bitmap.height : bitmap.width;
      canvas.height = sideways ? bitmap.width : bitmap.height;
      const context = canvas.getContext("2d");
      if (!context) throw new Error("Image processing is unavailable.");
      context.translate(canvas.width / 2, canvas.height / 2);
      context.rotate((degrees * Math.PI) / 180);
      context.drawImage(bitmap, -bitmap.width / 2, -bitmap.height / 2);
      bitmap.close();
      const rotated = await canvasToBlob(canvas);
      const nextUrl = URL.createObjectURL(rotated);
      objectUrlsRef.current.push(nextUrl);
      URL.revokeObjectURL(imageUrl);
      setImageUrl(nextUrl);
      const rotatedBitmap = await createImageBitmap(rotated);
      setAspect(rotatedBitmap.width / rotatedBitmap.height);
      rotatedBitmap.close();
      setCropArea(null);
      setCrop({ x: 0, y: 0 });
      setZoom(1);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not rotate the image.");
    } finally {
      setBusy(false);
    }
  }

  async function previewScan() {
    if (!imageUrl || !cropArea) return;
    setBusy(true);
    setError("");
    try {
      const image = await cropImage(imageUrl, cropArea);
      const nextUrl = URL.createObjectURL(image);
      objectUrlsRef.current.push(nextUrl);
      if (previewUrl) URL.revokeObjectURL(previewUrl);
      setPreviewUrl(nextUrl);
      setImageFile(new File([image], "scanned-document.jpg", { type: "image/jpeg" }));
      setStage("preview");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not crop the document.");
    } finally {
      setBusy(false);
    }
  }

  async function downloadPdf() {
    if (!previewUrl || !imageFile) return;
    setBusy(true);
    setError("");
    try {
      const { jsPDF } = await import("jspdf");
      const bitmap = await createImageBitmap(imageFile);
      const imageData = await blobToDataUrl(imageFile);
      const pdf = new jsPDF({
        orientation: bitmap.width > bitmap.height ? "landscape" : "portrait",
        unit: "pt",
        format: [bitmap.width, bitmap.height],
      });
      bitmap.close();
      pdf.addImage(
        imageData,
        "JPEG",
        0,
        0,
        pdf.internal.pageSize.getWidth(),
        pdf.internal.pageSize.getHeight(),
      );
      pdf.save("scanned-document.pdf");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create the PDF.");
    } finally {
      setBusy(false);
    }
  }

  async function useScan() {
    if (!imageFile || !previewUrl) return;
    setBusy(true);
    setError("");
    let terminateWorker: (() => Promise<unknown>) | undefined;
    try {
      const { createWorker } = await import("tesseract.js");
      const worker = await createWorker("eng");
      terminateWorker = () => worker.terminate();
      const result = await worker.recognize(imageFile);
      await onUseScan(imageFile, result.data.text);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not read text from the scan.");
    } finally {
      await terminateWorker?.();
      setBusy(false);
    }
  }

  function retake() {
    if (imageUrl) URL.revokeObjectURL(imageUrl);
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setImageUrl("");
    setPreviewUrl("");
    setImageFile(null);
    setCropArea(null);
    setDetected(false);
    setError("");
    setStage("camera");
  }

  return (
    <section className="space-y-4 rounded-xl border bg-white p-4" aria-label="Document scanner">
      <div className="flex items-center justify-between gap-3">
        <h2 className="text-xl font-semibold">Scan document</h2>
        <button type="button" onClick={onCancel} className="min-h-11 px-3">
          Close
        </button>
      </div>

      {stage === "camera" && (
        <>
          <video
            ref={videoRef}
            autoPlay
            playsInline
            muted
            className="max-h-[65vh] w-full rounded-lg bg-slate-950 object-contain"
            aria-label="Live camera preview"
          />
          <button
            type="button"
            onClick={capture}
            disabled={busy || Boolean(error)}
            className="min-h-11 rounded-lg bg-primary px-5 text-white disabled:opacity-60"
          >
            {busy ? "Detecting document..." : "Capture document"}
          </button>
          <label className="inline-flex min-h-11 cursor-pointer items-center justify-center rounded-lg border px-4">
            Choose a photo
            <input
              type="file"
              accept="image/*"
              capture="environment"
              aria-label="Choose a photo from your device"
              className="sr-only"
              disabled={busy}
              onChange={(event) => {
                const file = event.currentTarget.files?.[0];
                if (file) void prepareImage(file);
                event.currentTarget.value = "";
              }}
            />
          </label>
        </>
      )}

      {stage === "edit" && imageUrl && (
        <>
          <div className="relative h-[55vh] min-h-72 overflow-hidden rounded-lg bg-slate-950">
            <Cropper
              image={imageUrl}
              crop={crop}
              zoom={zoom}
              aspect={aspect}
              onCropChange={setCrop}
              onZoomChange={setZoom}
              onCropComplete={(_, area) => setCropArea(area)}
            />
          </div>
          <label className="block text-sm">
            Crop
            <input
              aria-label="Crop zoom"
              type="range"
              min="1"
              max="3"
              step="0.05"
              value={zoom}
              onChange={(event) => setZoom(Number(event.target.value))}
              className="mt-2 block w-full"
            />
          </label>
          <div className="flex flex-wrap gap-3">
            <button type="button" onClick={() => rotate(-90)} disabled={busy} className="min-h-11 rounded-lg border px-4">
              Rotate left
            </button>
            <button type="button" onClick={() => rotate(90)} disabled={busy} className="min-h-11 rounded-lg border px-4">
              Rotate right
            </button>
            <button
              type="button"
              onClick={previewScan}
              disabled={busy || !cropArea}
              className="min-h-11 rounded-lg bg-primary px-5 text-white disabled:opacity-60"
            >
              Preview scan
            </button>
            <button type="button" onClick={retake} disabled={busy} className="min-h-11 px-4">
              Retake
            </button>
          </div>
          {detected ? (
            <p className="text-sm text-slate-600">Document edges detected and corrected.</p>
          ) : (
            <p className="text-sm text-soon">No clear page boundary found. Adjust the crop manually.</p>
          )}
        </>
      )}

      {stage === "preview" && previewUrl && (
        <>
          <img
            src={previewUrl}
            alt="Cropped and enhanced document preview"
            className="max-h-[65vh] w-full rounded-lg object-contain"
          />
          <div className="flex flex-wrap gap-3">
            <button type="button" onClick={downloadPdf} disabled={busy} className="min-h-11 rounded-lg border px-4">
              Save as PDF
            </button>
            <button type="button" onClick={() => setStage("edit")} disabled={busy} className="min-h-11 px-4">
              Adjust crop
            </button>
            <button type="button" onClick={retake} disabled={busy} className="min-h-11 px-4">
              Retake
            </button>
            <button
              type="button"
              onClick={useScan}
              disabled={busy}
              className="min-h-11 rounded-lg bg-primary px-5 text-white disabled:opacity-60"
            >
              {busy ? "Reading text..." : "Use scan"}
            </button>
          </div>
        </>
      )}

      {error && <p role="alert" className="text-expired">{error}</p>}
    </section>
  );
}

function canvasToBlob(canvas: HTMLCanvasElement): Promise<Blob> {
  return new Promise((resolve, reject) => {
    canvas.toBlob(
      (blob) => (blob ? resolve(blob) : reject(new Error("Image encoding failed."))),
      "image/jpeg",
      0.92,
    );
  });
}

function blobToDataUrl(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      if (typeof reader.result === "string") resolve(reader.result);
      else reject(new Error("Could not prepare the PDF image."));
    };
    reader.onerror = () => reject(new Error("Could not prepare the PDF image."));
    reader.readAsDataURL(blob);
  });
}

async function cropImage(imageUrl: string, area: Area): Promise<Blob> {
  const bitmap = await createImageBitmap(await (await fetch(imageUrl)).blob());
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(area.width);
  canvas.height = Math.round(area.height);
  const context = canvas.getContext("2d");
  if (!context) {
    bitmap.close();
    throw new Error("Image processing is unavailable.");
  }
  context.drawImage(
    bitmap,
    area.x,
    area.y,
    area.width,
    area.height,
    0,
    0,
    canvas.width,
    canvas.height,
  );
  bitmap.close();
  return canvasToBlob(canvas);
}
