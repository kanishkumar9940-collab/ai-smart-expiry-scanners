import re
from datetime import date
from uuid import UUID

from sqlalchemy.orm import Session

from app.repositories.inventory_repo import InventoryRepository


class InventoryQueryService:
    def __init__(self, db: Session) -> None:
        self.repo = InventoryRepository(db)

    def answer(self, user_id: UUID, question: str) -> tuple[str, dict]:
        normalized = " ".join(question.casefold().split())
        today = date.today()
        records = self.repo.products_for_user(user_id)
        products = [_product(record) for record in records]

        if any(term in normalized for term in ("medicine", "medication", "drug")):
            return "unsupported", {}

        if _asks_about_missing_dates(normalized):
            missing_expiry = [
                product for product in products if product["effective_expiry_date"] is None
            ]
            missing_mfg = [product for product in products if product["mfg_date"] is None]
            missing_packing = [product for product in products if product["packing_date"] is None]
            missing_any = [
                product
                for product in products
                if product["effective_expiry_date"] is None
                or product["mfg_date"] is None
                or product["packing_date"] is None
            ]
            return "missing_dates", {
                "as_of_date": today.isoformat(),
                "total_products": len(products),
                "missing_counts": {
                    "expiry_or_best_before": len(missing_expiry),
                    "manufacturing": len(missing_mfg),
                    "packing": len(missing_packing),
                },
                "products_missing_expiry_or_best_before": missing_expiry,
                "products_missing_manufacturing_date": missing_mfg,
                "products_missing_packing_date": missing_packing,
                "products_with_any_missing_date": missing_any,
            }

        if "expire this month" in normalized or "expiring this month" in normalized:
            end_of_month = (
                today.replace(year=today.year + 1, month=1, day=1)
                if today.month == 12
                else today.replace(month=today.month + 1, day=1)
            )
            expiring = [
                product
                for product in products
                if product["effective_expiry_date"] is not None
                and today.isoformat() <= product["effective_expiry_date"] < end_of_month.isoformat()
            ]
            return "expiring_this_month", {
                "month": today.strftime("%B %Y"),
                "count": len(expiring),
                "products": expiring,
            }

        if "expired" in normalized:
            expired = [
                product
                for product in products
                if product["effective_expiry_date"] is not None
                and product["effective_expiry_date"] < today.isoformat()
            ]
            return "expired_products", {
                "today": today.isoformat(),
                "count": len(expired),
                "products": expired,
            }

        if any(
            term in normalized for term in ("expires first", "expire first", "earliest", "soonest")
        ):
            dated_products = [product for product in products if product["effective_expiry_date"]]
            earliest = min(
                dated_products,
                key=lambda product: (
                    product["effective_expiry_date"],
                    product["name"].casefold(),
                ),
                default=None,
            )
            return "earliest_expiry", {
                "product": earliest,
            }

        selected_category = _requested_category(normalized)
        if selected_category:
            matching = [product for product in products if product["category"] == selected_category]
            return "category_count", {
                "category": selected_category,
                "count": len(matching),
                "products": matching,
            }

        if "categor" in normalized or "household" in normalized:
            return "category_counts", {
                "total_products": len(products),
                "category_counts": _category_counts(products),
                "products": products,
            }

        if any(term in normalized for term in ("expir", "best before")):
            dated_products = [
                product for product in products if product["effective_expiry_date"] is not None
            ]
            return "expiry_dates", {
                "as_of_date": today.isoformat(),
                "count": len(dated_products),
                "products": dated_products,
            }

        if any(term in normalized for term in ("how many", "count", "number of")):
            return "product_count", {
                "count": len(products),
                "products": products,
            }

        return "unsupported", {}


def _product(record) -> dict:
    effective_expiry = record.expiry_date or record.best_before_date
    return {
        "id": str(record.id),
        "name": record.product_name,
        "brand": record.brand,
        "category": record.category or "uncategorized",
        "mfg_date": record.mfg_date.isoformat() if record.mfg_date else None,
        "packing_date": record.packing_date.isoformat() if record.packing_date else None,
        "expiry_date": record.expiry_date.isoformat() if record.expiry_date else None,
        "best_before_date": (
            record.best_before_date.isoformat() if record.best_before_date else None
        ),
        "effective_expiry_date": (effective_expiry.isoformat() if effective_expiry else None),
        "batch_number": record.batch_number,
        "quantity": record.quantity,
    }


def _asks_about_missing_dates(question: str) -> bool:
    return ("no " in question and "date" in question) or any(
        phrase in question
        for phrase in (
            "missing",
            "without",
            "no expiry",
            "not recorded",
            "not detected",
            "don't have",
        )
    )


def _requested_category(question: str) -> str | None:
    categories = {
        "food": ("food", "grocery", "groceries"),
        "cosmetic": ("cosmetic", "cosmetics"),
        "other": ("other",),
    }
    for category, aliases in categories.items():
        if any(re.search(rf"\b{re.escape(alias)}\b", question) for alias in aliases):
            if any(term in question for term in ("how many", "count", "number of", "show", "list")):
                return category
    return None


def _category_counts(products: list[dict]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for product in products:
        category = product["category"]
        counts[category] = counts.get(category, 0) + 1
    return counts
