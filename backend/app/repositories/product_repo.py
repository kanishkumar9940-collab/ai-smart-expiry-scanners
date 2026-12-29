from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.product import ProductRecord


class ProductRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def by_submission(
        self,
        user_id: UUID,
        submission_id: UUID,
    ) -> list[ProductRecord]:
        statement = (
            select(ProductRecord)
            .where(
                ProductRecord.user_id == user_id,
                ProductRecord.submission_id == submission_id,
            )
            .order_by(ProductRecord.product_index)
        )
        return list(self.db.scalars(statement).all())

    def create_many(self, records: list[ProductRecord]) -> list[ProductRecord]:
        try:
            self.db.add_all(records)
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise
        return records

    def list_for_user(self, user_id: UUID) -> list[ProductRecord]:
        statement = (
            select(ProductRecord)
            .where(ProductRecord.user_id == user_id)
            .order_by(ProductRecord.created_at.desc(), ProductRecord.product_index)
        )
        return list(self.db.scalars(statement).all())

    def get_for_user(self, product_id: UUID, user_id: UUID) -> ProductRecord | None:
        statement = select(ProductRecord).where(
            ProductRecord.id == product_id,
            ProductRecord.user_id == user_id,
        )
        return self.db.scalar(statement)

    def delete(self, record: ProductRecord) -> None:
        self.db.delete(record)
        self.db.commit()

    def image_reference_in_use(self, image_reference: str) -> bool:
        statement = select(ProductRecord.id).where(
            ProductRecord.image_reference == image_reference
        )
        return self.db.scalar(statement) is not None
