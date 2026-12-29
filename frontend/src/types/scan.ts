export type ScanStatus =
  | "EXPIRED"
  | "EXPIRING_SOON"
  | "NOT_EXPIRED"
  | "UNKNOWN";

export type Category = "food" | "medicine" | "cosmetic" | "other";
export type DateSource = "printed" | "calculated" | "manual";

export interface AnalyzeItem {
  product_name: string;
  batch_number: string | null;
  quantity: number | null;
  category: Category;
  mfg_date: string | null;
  expiry_date: string | null;
  source: "printed" | "calculated" | null;
  status: ScanStatus;
  raw_text: string;
  needs_confirmation: boolean;
  needs_correction: boolean;
}

export interface AnalyzeResult extends AnalyzeItem {
  items: AnalyzeItem[];
  invoice_fingerprint: string;
  physical_detection?: PhysicalDetection | null;
  product_analysis?: ProductAnalysis | null;
}

export interface ProductAnalysis {
  analysis_id: string;
  status: "complete" | "unavailable";
  product_count: number | null;
  as_of_date: string;
  expiring_soon_days: number;
  products: ProductPreview[];
  image_width: number | null;
  image_height: number | null;
  message: string | null;
}

export interface ProductPreview {
  product_index: number;
  detected_label: string | null;
  detection_confidence: number | null;
  bounding_box: {
    x_min: number;
    y_min: number;
    x_max: number;
    y_max: number;
  } | null;
  product_name: string | null;
  brand: string | null;
  category: Category | null;
  mfg_date: string | null;
  packing_date: string | null;
  expiry_date: string | null;
  best_before_date: string | null;
  best_before_duration: string | null;
  batch_number: string | null;
  mrp: number | null;
  quantity: string | null;
  ingredients: string | null;
  other_information: string | null;
  expiry_status: ProductExpiryStatus;
  ocr_confidence: number | null;
  ocr_text: string;
}

export type ProductExpiryStatus = "EXPIRED" | "EXPIRING_SOON" | "VALID" | "UNKNOWN";

export interface PhysicalDetection {
  status: "complete" | "unavailable";
  product_count: number | null;
  products: Array<{
    label: string;
    confidence: number;
    bounding_box: {
      x_min: number;
      y_min: number;
      x_max: number;
      y_max: number;
    };
  }>;
  image_width: number | null;
  image_height: number | null;
  model: string | null;
  message: string | null;
}

export interface ProductRecord {
  id: string;
  submission_id: string;
  product_index: number;
  product_name: string;
  brand: string | null;
  category: Category | null;
  mfg_date: string | null;
  packing_date: string | null;
  expiry_date: string | null;
  best_before_date: string | null;
  best_before_duration: string | null;
  batch_number: string | null;
  mrp: number | null;
  quantity: string | null;
  ingredients: string | null;
  other_information: string | null;
  detected_label: string | null;
  detection_confidence: number | null;
  ocr_confidence: number | null;
  ocr_text: string | null;
  expiry_status: ProductExpiryStatus;
  image_url: string | null;
  created_at: string;
  updated_at: string;
}

export type ProductRecordInput = Omit<
  ProductPreview,
  "expiry_status" | "bounding_box" | "product_name"
> & { product_name: string };

export type ProductRecordUpdate = Partial<
  Pick<
    ProductRecord,
    | "product_name"
    | "brand"
    | "category"
    | "mfg_date"
    | "packing_date"
    | "expiry_date"
    | "best_before_date"
    | "best_before_duration"
    | "batch_number"
    | "mrp"
    | "quantity"
    | "ingredients"
    | "other_information"
  >
>;

export interface ProductRecordList {
  items: ProductRecord[];
  total: number;
}

export interface ProductSaveResult {
  items: ProductRecord[];
  saved_count: number;
  idempotent: boolean;
}

export interface Scan {
  id: string;
  product_name: string;
  batch_number: string | null;
  quantity: number | null;
  category: Category;
  mfg_date: string | null;
  expiry_date: string;
  date_source: DateSource;
  ocr_text: string | null;
  status: ScanStatus;
  created_at: string;
}

export interface ScanCreate {
  product_name: string;
  batch_number: string | null;
  quantity: number | null;
  category: Category;
  mfg_date: string | null;
  expiry_date: string;
  date_source: DateSource;
  ocr_text: string | null;
}

export interface ImportResult {
  inserted: number;
  updated: number;
  unchanged: number;
  rejected: number;
  rejected_items: Array<{ index: number; reason: string }>;
  idempotent: boolean;
}

export interface ScanList {
  items: Scan[];
  total: number;
  page: number;
}

export interface DashboardSummary {
  total_products: number;
  expiring_soon_days: number;
  expired: number;
  expiring_soon: number;
  not_expired: number;
  unknown: number;
  expiring_soon_items: DashboardProductSummary[];
  notifications: ExpiryNotification[];
}

export interface DashboardProductSummary {
  id: string;
  record_type: "product" | "scan";
  product_name: string;
  brand: string | null;
  category: Category | null;
  quantity: string | null;
  expiry_date: string;
}

export type ExpiryNotificationStatus =
  | "EXPIRED"
  | "EXPIRING_WITHIN_7_DAYS"
  | "EXPIRING_WITHIN_30_DAYS"
  | "VALID"
  | "UNKNOWN";

export interface ExpiryNotification {
  id: string;
  record_type: "product" | "scan";
  product_name: string;
  category: Category | null;
  quantity: string | null;
  expiry_date: string | null;
  days_remaining: number | null;
  status: ExpiryNotificationStatus;
}

