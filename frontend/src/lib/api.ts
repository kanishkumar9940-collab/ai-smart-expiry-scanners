import type {
  AnalyzeResult,
  DashboardSummary,
  ImportResult,
  ProductRecord,
  ProductRecordInput,
  ProductRecordList,
  ProductRecordUpdate,
  ProductSaveResult,
  Scan,
  ScanCreate,
  ScanList,
} from "../types/scan";
import type { ChatResponse } from "../types/chat";

export function resolveApiBase(
  configuredValue: string | undefined,
  isProduction = import.meta.env.PROD,
): string {
  const configured = configuredValue?.trim();
  if (!configured) return "/api/v1";

  if (configured.startsWith("/")) {
    const relative = configured.replace(/\/+$/, "");
    return relative || "/api/v1";
  }

  let url: URL;
  try {
    url = new URL(configured);
  } catch {
    throw new Error(
      "VITE_API_URL must be a root-relative path or an absolute http(s) URL.",
    );
  }

  if (url.protocol !== "https:" && isProduction) {
    throw new Error("VITE_API_URL must use HTTPS in production.");
  }
  if (url.protocol !== "http:" && url.protocol !== "https:") {
    throw new Error("VITE_API_URL must use HTTP or HTTPS.");
  }
  if (url.search || url.hash) {
    throw new Error("VITE_API_URL must not include a query string or fragment.");
  }

  const pathname = url.pathname.replace(/\/+$/, "");
  url.pathname = pathname === "" || pathname === "/" ? "/api/v1" : pathname;
  url.search = "";
  url.hash = "";
  return url.toString().replace(/\/+$/, "");
}

export function buildApiUrl(path: string, baseUrl = API_BASE): string {
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  return `${baseUrl}${normalizedPath}`;
}

const API_BASE = resolveApiBase(import.meta.env.VITE_API_URL);
let csrfToken: string | null = null;
export const AUTH_UNAUTHORIZED_EVENT = "expiry-scanner:unauthorized";

export interface AuthSession {
  user: { id: string; email: string };
  csrf_token: string;
}

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export function setCsrfToken(value: string | null) {
  csrfToken = value;
}

function requestHeaders(options: RequestInit): Headers {
  const headers = new Headers(options.headers);
  if (!(options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }
  const method = (options.method || "GET").toUpperCase();
  if (csrfToken && !["GET", "HEAD", "OPTIONS"].includes(method)) {
    headers.set("X-CSRF-Token", csrfToken);
  }
  return headers;
}

function notifyUnauthorized(path: string, response: Response) {
  if (
    response.status === 401 &&
    !["/auth/session", "/auth/login", "/auth/register", "/auth/logout"].includes(path)
  ) {
    window.dispatchEvent(new Event(AUTH_UNAUTHORIZED_EVENT));
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(buildApiUrl(path), {
    ...options,
    credentials: "include",
    headers: requestHeaders(options),
  });
  notifyUnauthorized(path, response);
  if (!response.ok) {
    let message = "The request failed";
    try {
      const body = await response.json();
      message = body.error?.message || message;
    } catch {
      // Keep the generic message for non-JSON responses.
    }
    throw new ApiError(message, response.status);
  }
  return response.json() as Promise<T>;
}

export function register(email: string, password: string) {
  return request<AuthSession>("/auth/register", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
}

export function login(email: string, password: string) {
  return request<AuthSession>("/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
}

export function getSession() {
  return request<AuthSession>("/auth/session");
}

export function logout() {
  return request<{ logged_out: boolean }>("/auth/logout", { method: "POST" });
}

export function analyze(file: File | Blob, filename = "scan", ocrText?: string) {
  const form = new FormData();
  form.append("file", file, filename);
  if (ocrText !== undefined) form.append("ocr_text", ocrText);
  return request<AnalyzeResult>("/scans/analyze", {
    method: "POST",
    body: form,
  });
}

export async function processDocumentImage(file: File): Promise<{ image: Blob; detected: boolean }> {
  const form = new FormData();
  form.append("file", file, file.name);
  const options = { method: "POST", body: form };

  const response = await fetch(buildApiUrl("/scans/document/process"), {
    ...options,
    credentials: "include",
    headers: requestHeaders(options),
  });
  notifyUnauthorized("/scans/document/process", response);
  if (!response.ok) {
    let message = "Could not process the document image";
    try {
      const body = await response.json();
      message = body.error?.message || message;
    } catch {
      // Keep the generic message for non-JSON responses.
    }
    throw new ApiError(message, response.status);
  }
  return {
    image: await response.blob(),
    detected: response.headers.get("X-Document-Detected") === "true",
  };
}

export function saveScan(data: ScanCreate) {
  return request<Scan>("/scans", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export function importScans(
  invoice_fingerprint: string,
  items: ScanCreate[],
) {
  return request<ImportResult>("/scans/import", {
    method: "POST",
    body: JSON.stringify({ invoice_fingerprint, items }),
  });
}

export function confirmProducts(
  analysisId: string,
  products: ProductRecordInput[],
  image: File,
) {
  const form = new FormData();
  form.append("payload", JSON.stringify({ analysis_id: analysisId, products }));
  form.append("file", image, image.name);
  return request<ProductSaveResult>("/products/confirm", {
    method: "POST",
    body: form,
  });
}

export function listProducts() {
  return request<ProductRecordList>("/products");
}

export function updateProduct(id: string, changes: ProductRecordUpdate) {
  return request<ProductRecord>(`/products/${id}`, {
    method: "PATCH",
    body: JSON.stringify(changes),
  });
}

export function deleteProduct(id: string) {
  return request<{ deleted: boolean }>(`/products/${id}`, { method: "DELETE" });
}

export async function fetchProductImage(id: string): Promise<Blob> {
  const response = await fetch(buildApiUrl(`/products/${id}/image`), {
    credentials: "include",
  });
  notifyUnauthorized(`/products/${id}/image`, response);
  if (!response.ok) {
    let message = "Could not load product image";
    try {
      const body = await response.json();
      message = body.error?.message || message;
    } catch {
      // Keep the generic message for non-JSON responses.
    }
    throw new ApiError(message, response.status);
  }
  return response.blob();
}

export function listScans(status?: string, query?: string, page = 1) {
  const params = new URLSearchParams({ page: String(page) });
  if (status) params.set("status", status);
  if (query) params.set("q", query);
  return request<ScanList>(`/scans?${params}`);
}

export function deleteScan(id: string) {
  return request<{ deleted: boolean }>(`/scans/${id}`, { method: "DELETE" });
}

export function dashboard() {
  return request<DashboardSummary>("/dashboard/summary");
}

export function chat(question: string) {
  return request<ChatResponse>("/chat", {
    method: "POST",
    body: JSON.stringify({ question }),
  });
}

