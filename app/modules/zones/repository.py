from sqlalchemy import asc, desc, func, select
from sqlalchemy.orm import Session

from app.modules.zones.models import Zone


class ZoneRepository:
    """Accès aux données PostgreSQL pour l'entité Zone."""

    SORT_COLUMNS = {
        "id": Zone.id,
        "nom": Zone.nom,
        "code_postal": Zone.code_postal,
        "created_at": Zone.created_at,
        "updated_at": Zone.updated_at,
    }

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, zone_id: int) -> Zone | None:
        return self.db.get(Zone, zone_id)

    def get_by_nom(self, nom: str) -> Zone | None:
        stmt = select(Zone).where(func.lower(Zone.nom) == nom.lower())
        return self.db.scalar(stmt)

    def list_paginated(
        self,
        offset: int = 0,
        limit: int = 20,
        sort_by: str = "id",
        descending: bool = False,
    ) -> tuple[list[Zone], int]:
        total = self.db.scalar(select(func.count()).select_from(Zone)) or 0
        column = self.SORT_COLUMNS[sort_by]
        order_expr = desc(column) if descending else asc(column)
        stmt = select(Zone).order_by(order_expr)
        if column is not Zone.id:
            stmt = stmt.order_by(asc(Zone.id))
        stmt = stmt.offset(offset).limit(limit)
        items = list(self.db.scalars(stmt).all())
        return items, total

    def create(self, zone: Zone) -> Zone:
        self.db.add(zone)
        self.db.flush()
        self.db.refresh(zone)
        return zone

    def update(self, zone: Zone, data: dict[str, object]) -> Zone:
        for field, value in data.items():
            setattr(zone, field, value)
        self.db.flush()
        self.db.refresh(zone)
        return zone

    def delete(self, zone: Zone) -> None:
        self.db.delete(zone)
        self.db.flush()