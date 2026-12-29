from sqlalchemy.orm import Session

from app.schemas.chat import ChatResponse
from app.services.inventory_query_service import InventoryQueryService

NO_MATCHING_PRODUCTS = "No matching food or household products were found in your saved inventory."


class ChatService:
    def __init__(self, db: Session) -> None:
        self.query_service = InventoryQueryService(db)

    def answer(self, user_id, question: str) -> ChatResponse:
        query_type, facts = self.query_service.answer(user_id, question)
        return ChatResponse(
            answer=_format_answer(query_type, facts),
            query_type=query_type,
            facts=facts,
        )


def _format_answer(query_type: str, facts: dict) -> str:
    if query_type == "unsupported":
        return NO_MATCHING_PRODUCTS

    if query_type == "product_count":
        count = facts["count"]
        if count == 0:
            return NO_MATCHING_PRODUCTS
        noun = "product" if count == 1 else "products"
        return f"You have {count} saved food and household {noun}."

    if query_type == "category_count":
        count = facts["count"]
        if count == 0:
            return NO_MATCHING_PRODUCTS
        noun = "product" if count == 1 else "products"
        return f"There are {count} saved {facts['category']} {noun}."

    if query_type == "category_counts":
        counts = facts["category_counts"]
        if not counts:
            return NO_MATCHING_PRODUCTS
        breakdown = ", ".join(f"{category}: {count}" for category, count in sorted(counts.items()))
        return f"Saved products by recorded category: {breakdown}."

    if query_type == "expiring_this_month":
        return _product_list_answer(
            facts["products"],
            f"products with an expiry or best-before date in {facts['month']}",
        )

    if query_type == "expired_products":
        return _product_list_answer(facts["products"], "products past their recorded date")

    if query_type == "earliest_expiry":
        product = facts["product"]
        if product is None:
            return NO_MATCHING_PRODUCTS
        return (
            f"{product['name']} has the earliest recorded expiry or best-before date: "
            f"{product['effective_expiry_date']}."
        )

    if query_type == "missing_dates":
        if not facts["products_with_any_missing_date"]:
            return NO_MATCHING_PRODUCTS
        counts = facts["missing_counts"]
        missing_any = len(facts["products_with_any_missing_date"])
        return (
            f"{missing_any} of {facts['total_products']} saved products have at least "
            f"one missing date. Missing expiry or best-before: "
            f"{counts['expiry_or_best_before']}; manufacturing: {counts['manufacturing']}; "
            f"packing: {counts['packing']}."
        )

    if query_type == "expiry_dates":
        if not facts["products"]:
            return NO_MATCHING_PRODUCTS
        return _product_list_answer(facts["products"], "saved products and their dates")

    return NO_MATCHING_PRODUCTS


def _product_list_answer(products: list[dict], description: str) -> str:
    if not products:
        return NO_MATCHING_PRODUCTS
    details = []
    for product in products:
        expiry = product["effective_expiry_date"] or "not recorded"
        details.append(f"{product['name']} ({expiry})")
    return f"Saved {description}: " + "; ".join(details) + "."
