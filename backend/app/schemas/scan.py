from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator

Category = Literal["food", "medicine", "cosmetic", "other"]
DateSource = Literal["printed", "calculated", "manual"]
ScanStatus = Literal["EXPIRED", "EXPIRING_SOON", "NOT_EXPIRED", "UNKNOWN"]
DetectionStatus = Literal["complete", "unavailable"]
ProductStatus = Literal["EXPIRED", "EXPIRING_SOON", "VALID", "UNKNOWN"]


class AnalyzeItem(BaseModel):
    product_name: str
    batch_number: str | None = None
    quantity: int | None = None
    category: Category = "medicine"
    mfg_date: date | None
    expiry_date: date | None
    source: Literal["printed", "calculated"] | None
    status: ScanStatus
    raw_text: str
    needs_confirmation: bool = True
    needs_correction: bool = False


class ProductBoundingBox(BaseModel):
    x_min: float
    y_min: float
    x_max: float
    y_max: float


class DetectedProduct(BaseModel):
    label: str
    confidence: float = Field(ge=0, le=1)
    bounding_box: ProductBoundingBox


class PhysicalDetection(BaseModel):
    status: DetectionStatus
    product_count: int | None
    products: list[DetectedProduct] = Field(default_factory=list)
    image_width: int | None = None
    image_height: int | None = None
    model: str | None = None
    message: str | None = None

    @model_validator(mode="after")
    def validate_count(self) -> "PhysicalDetection":
        if self.status == "complete" and self.product_count != len(self.products):
            raise ValueError("Product count must match the detected product list")
        if self.status == "unavailable" and self.product_count is not None:
            raise ValueError("Unavailable detection cannot report a product count")
        return self


class ProductPreview(BaseModel):
    product_index: int = Field(ge=0)
    detected_label: str | None = None
    detection_confidence: float | None = Field(default=None, ge=0, le=1)
    bounding_box: ProductBoundingBox | None = None
    product_name: str | None = None
    brand: str | None = None
    category: Category | None = None
    mfg_date: date | None = None
    packing_date: date | None = None
    expiry_date: date | None = None
    best_before_date: date | None = None
    best_before_duration: str | None = None
    batch_number: str | None = None
    mrp: float | None = Field(default=None, ge=0)
    quantity: str | None = None
    ingredients: str | None = None
    other_information: str | None = None
    expiry_status: ProductStatus
    ocr_confidence: float | None = Field(default=None, ge=0, le=1)
    ocr_text: str = ""


class ProductAnalysis(BaseModel):
    analysis_id: UUID
    status: DetectionStatus
    product_count: int | None
    as_of_date: date = Field(default_factory=date.today)
    expiring_soon_days: int = 30
    products: list[ProductPreview] = Field(default_factory=list)
    image_width: int | None = None
    image_height: int | None = None
    message: str | None = None

    @model_validator(mode="after")
    def validate_count(self) -> "ProductAnalysis":
        if self.status == "complete" and self.product_count != len(self.products):
            raise ValueError("Product count must match the analyzed product list")
        if self.status == "unavailable" and self.product_count is not None:
            raise ValueError("Unavailable analysis cannot report a product count")
        return self


class ScanAnalyzeResponse(AnalyzeItem):
    items: list[AnalyzeItem] = Field(default_factory=list)
    invoice_fingerprint: str
    physical_detection: PhysicalDetection | None = None
    product_analysis: ProductAnalysis | None = None


class ProductRecordCreate(BaseModel):
    product_index: int = Field(ge=0)
    product_name: str = Field(min_length=1, max_length=200)
    brand: str | None = Field(default=None, max_length=120)
    category: Category | None = None
    mfg_date: date | None = None
    packing_date: date | None = None
    expiry_date: date | None = None
    best_before_date: date | None = None
    best_before_duration: str | None = Field(default=None, max_length=120)
    batch_number: str | None = Field(default=None, max_length=100)
    mrp: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    quantity: str | None = Field(default=None, max_length=100)
    ingredients: str | None = Field(default=None, max_length=2000)
    other_information: str | None = Field(default=None, max_length=4000)
    detected_label: str | None = Field(default=None, max_length=200)
    detection_confidence: float | None = Field(default=None, ge=0, le=1)
    ocr_confidence: float | None = Field(default=None, ge=0, le=1)
    ocr_text: str | None = Field(default=None, max_length=100_000)

    @model_validator(mode="after")
    def validate_dates(self) -> "ProductRecordCreate":
        final_date = self.expiry_date or self.best_before_date
        if self.mfg_date and final_date and final_date < self.mfg_date:
            raise ValueError("Expiry date cannot be before manufacturing date")
        if self.packing_date and final_date and final_date < self.packing_date:
            raise ValueError("Expiry date cannot be before packing date")
        return self


class ProductConfirmRequest(BaseModel):
    analysis_id: UUID
    products: list[ProductRecordCreate] = Field(min_length=1, max_length=20)

    @model_validator(mode="after")
    def validate_unique_indexes(self) -> "ProductConfirmRequest":
        indexes = [product.product_index for product in self.products]
        if len(indexes) != len(set(indexes)):
            raise ValueError("Each analyzed product may be saved only once")
        return self


class ProductRecordUpdate(BaseModel):
    product_name: str | None = Field(default=None, min_length=1, max_length=200)
    brand: str | None = Field(default=None, max_length=120)
    category: Category | None = None
    mfg_date: date | None = None
    packing_date: date | None = None
    expiry_date: date | None = None
    best_before_date: date | None = None
    best_before_duration: str | None = Field(default=None, max_length=120)
    batch_number: str | None = Field(default=None, max_length=100)
    mrp: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    quantity: str | None = Field(default=None, max_length=100)
    ingredients: str | None = Field(default=None, max_length=2000)
    other_information: str | None = Field(default=None, max_length=4000)

    @model_validator(mode="after")
    def validate_dates(self) -> "ProductRecordUpdate":
        final_date = self.expiry_date or self.best_before_date
        if self.mfg_date and final_date and final_date < self.mfg_date:
            raise ValueError("Expiry date cannot be before manufacturing date")
        if self.packing_date and final_date and final_date < self.packing_date:
            raise ValueError("Expiry date cannot be before packing date")
        return self


class ProductRecordResponse(BaseModel):
    id: str
    submission_id: UUID
    product_index: int
    product_name: str
    brand: str | None
    category: Category | None
    mfg_date: date | None
    packing_date: date | None
    expiry_date: date | None
    best_before_date: date | None
    best_before_duration: str | None
    batch_number: str | None
    mrp: float | None
    quantity: str | None
    ingredients: str | None
    other_information: str | None
    detected_label: str | None
    detection_confidence: float | None
    ocr_confidence: float | None
    ocr_text: str | None
    expiry_status: ProductStatus
    image_url: str | None
    created_at: datetime
    updated_at: datetime


class ProductRecordListResponse(BaseModel):
    items: list[ProductRecordResponse]
    total: int


class ProductSaveResponse(BaseModel):
    items: list[ProductRecordResponse]
    saved_count: int
    idempotent: bool = False


class OCRBlock(BaseModel):
    text: str
    score: float
    box: np.ndarray | None = None

    model_config = ConfigDict(arbitrary_types_allowed=True)

    @property
    def center_y(self) -> float:
        if self.box is None:
            return 0.0
        return float((self.box[:, 1].min() + self.box[:, 1].max()) / 2)

    @property
    def center_x(self) -> float:
        if self.box is None:
            return 0.0
        return float((self.box[:, 0].min() + self.box[:, 0].max()) / 2)

    @property
    def height(self) -> float:
        if self.box is None:
            return 0.0
        return float(self.box[:, 1].max() - self.box[:, 1].min())


class ScanCreate(BaseModel):
    product_name: str = Field(min_length=1, max_length=200)
    batch_number: str | None = None
    quantity: int | None = Field(default=None, ge=1)
    category: Category
    mfg_date: date | None = None
    expiry_date: date
    date_source: DateSource
    ocr_text: str | None = None

    @model_validator(mode="after")
    def validate_date_order(self) -> "ScanCreate":
        if self.mfg_date and self.expiry_date < self.mfg_date:
            raise ValueError("Expiry date cannot be before manufacturing date")
        return self


class ScanResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    product_name: str
    batch_number: str | None
    quantity: int | None
    category: Category
    mfg_date: date | None
    expiry_date: date
    date_source: DateSource
    ocr_text: str | None
    status: ScanStatus
    created_at: datetime


class ImportItem(BaseModel):
    product_name: str | None = None
    batch_number: str | None = None
    quantity: int | None = None
    category: Category = "medicine"
    mfg_date: date | None = None
    expiry_date: date | None = None
    date_source: DateSource = "manual"
    ocr_text: str | None = None
    source_row_index: int | None = None


class BulkImportRequest(BaseModel):
    invoice_fingerprint: str = Field(min_length=64, max_length=64)
    items: list[ImportItem] = Field(min_length=1)


class RejectedImportItem(BaseModel):
    index: int
    reason: str


class ImportResult(BaseModel):
    inserted: int
    updated: int
    unchanged: int
    rejected: int
    rejected_items: list[RejectedImportItem] = Field(default_factory=list)
    idempotent: bool = False


class ScanListResponse(BaseModel):
    items: list[ScanResponse]
    total: int
    page: int


class DashboardProductSummary(BaseModel):
    id: str
    record_type: Literal["product", "scan"]
    product_name: str
    brand: str | None
    category: Category | None
    quantity: str | None
    expiry_date: date


ExpiryNotificationStatus = Literal[
    "EXPIRED",
    "EXPIRING_WITHIN_7_DAYS",
    "EXPIRING_WITHIN_30_DAYS",
    "VALID",
    "UNKNOWN",
]


class ExpiryNotificationSummary(BaseModel):
    id: str
    record_type: Literal["product", "scan"]
    product_name: str
    category: Category | None
    quantity: str | None
    expiry_date: date | None
    days_remaining: int | None
    status: ExpiryNotificationStatus


class DashboardSummary(BaseModel):
    total_products: int
    expiring_soon_days: int
    expired: int
    expiring_soon: int
    not_expired: int
    unknown: int
    expiring_soon_items: list[DashboardProductSummary]
    notifications: list[ExpiryNotificationSummary]
