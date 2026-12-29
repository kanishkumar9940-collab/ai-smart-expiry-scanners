from datetime import date
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.scan import Scan


class ScanRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, user_id: UUID, data: dict) -> Scan:
        data = dict(data)
        data["normalized_name"] = normalize_name(data["product_name"])
        scan = Scan(user_id=user_id, **data)
        self.db.add(scan)
        self.db.commit()
        self.db.refresh(scan)
        return scan

    def add(self, user_id: UUID, data: dict) -> Scan:
        data = dict(data)
        data["normalized_name"] = normalize_name(data["product_name"])
        scan = Scan(user_id=user_id, **data)
        self.db.add(scan)
        self.db.flush()
        return scan

    def find_matching(
        self,
        user_id: UUID,
        normalized_name: str,
        batch_number: str | None,
        expiry_date: date,
    ) -> Scan | None:
        stmt = select(Scan).where(
            Scan.user_id == user_id,
            Scan.normalized_name == normalized_name,
            Scan.batch_number == batch_number,
            Scan.expiry_date == expiry_date,
        )
        return self.db.scalar(stmt)

    def get_for_user(self, scan_id: UUID, user_id: UUID) -> Scan | None:
        return self.db.scalar(
            select(Scan).where(Scan.id == scan_id, Scan.user_id == user_id)
        )

    def list_for_user(
        self, user_id: UUID, query: str | None, page: int
    ) -> tuple[list[Scan], int]:
        stmt = select(Scan).where(Scan.user_id == user_id)
        if query:
            stmt = stmt.where(Scan.product_name.ilike(f"%{query}%"))
        count = len(self.db.scalars(stmt).all())
        stmt = stmt.order_by(Scan.created_at.desc()).offset((page - 1) * 20).limit(20)
        return list(self.db.scalars(stmt).all()), count

    def delete_for_user(self, scan_id: UUID, user_id: UUID) -> bool:
        scan = self.get_for_user(scan_id, user_id)
        if scan is None:
            return False
        self.db.delete(scan)
        self.db.commit()
        return True

    def all_for_user(self, user_id: UUID) -> list[Scan]:
        stmt = select(Scan).where(Scan.user_id == user_id).order_by(Scan.expiry_date)
        return list(self.db.scalars(stmt).all())


def normalize_name(value: str) -> str:
    return " ".join(value.casefold().split())

