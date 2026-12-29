from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.product import ProductRecord


class InventoryRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def products_for_user(self, user_id: UUID) -> list[ProductRecord]:
        statement = (
            select(ProductRecord)
            .where(
                ProductRecord.user_id == user_id,
                or_(
                    ProductRecord.category.is_(None),
                    ProductRecord.category != "medicine",
                ),
            )
            .order_by(ProductRecord.created_at, ProductRecord.product_index)
        )
        return list(self.db.scalars(statement).all())
