from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session

from app.modules.colis.models import Colis, StatutColis


class ColisRepository:
    """Accès aux données PostgreSQL pour l'entité Colis."""

    SORT_COLUMNS = {
        "id": Colis.id,
        "poids": Colis.poids,
        "statut": Colis.statut,
        "priorite": Colis.priorite,
        "ville_destination": Colis.ville_destination,
        "client_id": Colis.client_id,
        "destinataire_id": Colis.destinataire_id,
        "zone_id": Colis.zone_id,
        "livreur_id": Colis.livreur_id,
        "created_at": Colis.created_at,
        "updated_at": Colis.updated_at,
    }

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, colis_id: int) -> Colis | None:
        return self.db.get(Colis, colis_id)

    def list_paginated(
        self,
        offset: int = 0,
        limit: int = 20,
        sort_by: str = "id",
        descending: bool = False,
        statut: StatutColis | None = None,
        priorite: str | None = None,
        ville_destination: str | None = None,
        zone_id: int | None = None,
        livreur_id: int | None = None,
        client_id: int | None = None,
        destinataire_id: int | None = None,
        search: str | None = None,
    ) -> tuple[list[Colis], int]:
        count_stmt = select(func.count()).select_from(Colis)
        stmt = select(Colis)

        if statut is not None:
            count_stmt = count_stmt.where(Colis.statut == statut)
            stmt = stmt.where(Colis.statut == statut)

        if priorite is not None and priorite.strip():
            normalized_priorite = priorite.strip().lower()
            count_stmt = count_stmt.where(
                func.lower(Colis.priorite) == normalized_priorite
            )
            stmt = stmt.where(func.lower(Colis.priorite) == normalized_priorite)

        if ville_destination is not None and ville_destination.strip():
            normalized_ville = ville_destination.strip().lower()
            count_stmt = count_stmt.where(
                func.lower(Colis.ville_destination) == normalized_ville
            )
            stmt = stmt.where(func.lower(Colis.ville_destination) == normalized_ville)

        for column, value in (
            (Colis.zone_id, zone_id),
            (Colis.livreur_id, livreur_id),
            (Colis.client_id, client_id),
            (Colis.destinataire_id, destinataire_id),
        ):
            if value is not None:
                count_stmt = count_stmt.where(column == value)
                stmt = stmt.where(column == value)

        if search is not None and search.strip():
            escaped = (
                search.strip()
                .replace("\\", "\\\\")
                .replace("%", "\\%")
                .replace("_", "\\_")
            )
            pattern = f"%{escaped}%"
            condition = or_(
                Colis.description.ilike(pattern, escape="\\"),
                Colis.priorite.ilike(pattern, escape="\\"),
                Colis.ville_destination.ilike(pattern, escape="\\"),
            )
            count_stmt = count_stmt.where(condition)
            stmt = stmt.where(condition)

        total = self.db.scalar(count_stmt) or 0
        order_col = self.SORT_COLUMNS[sort_by]
        order_expr = desc(order_col) if descending else asc(order_col)
        stmt = stmt.order_by(order_expr)
        if order_col is not Colis.id:
            stmt = stmt.order_by(asc(Colis.id))
        stmt = stmt.offset(offset).limit(limit)
        items = list(self.db.scalars(stmt).all())
        return items, total

    def create(self, colis: Colis) -> Colis:
        self.db.add(colis)
        self.db.flush()
        self.db.refresh(colis)
        return colis

    def update(self, colis: Colis, data: dict[str, object]) -> Colis:
        for field, value in data.items():
            setattr(colis, field, value)
        self.db.flush()
        self.db.refresh(colis)
        return colis

    def delete(self, colis: Colis) -> None:
        self.db.delete(colis)
        self.db.flush()
