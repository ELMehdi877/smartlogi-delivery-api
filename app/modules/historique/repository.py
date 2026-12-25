from sqlalchemy import asc, desc, func, select
from sqlalchemy.orm import Session

from app.modules.historique.models import HistoriqueLivraison


class HistoriqueRepository:
    """Accès aux données PostgreSQL pour l'entité HistoriqueLivraison."""

    SORT_COLUMNS = {
        "id": HistoriqueLivraison.id,
        "colis_id": HistoriqueLivraison.colis_id,
        "statut_colis": HistoriqueLivraison.statut_colis,
        "date_changement": HistoriqueLivraison.date_changement,
    }

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, historique_id: int) -> HistoriqueLivraison | None:
        return self.db.get(HistoriqueLivraison, historique_id)

    def list_paginated(
        self,
        offset: int = 0,
        limit: int = 20,
        sort_by: str = "date_changement",
        descending: bool = False,
        colis_id: int | None = None,
        statut_colis: str | None = None,
    ) -> tuple[list[HistoriqueLivraison], int]:
        count_stmt = select(func.count()).select_from(HistoriqueLivraison)
        stmt = select(HistoriqueLivraison)

        if colis_id is not None:
            count_stmt = count_stmt.where(HistoriqueLivraison.colis_id == colis_id)
            stmt = stmt.where(HistoriqueLivraison.colis_id == colis_id)

        if statut_colis is not None and statut_colis.strip():
            normalized = statut_colis.strip().lower()
            count_stmt = count_stmt.where(
                func.lower(HistoriqueLivraison.statut_colis) == normalized
            )
            stmt = stmt.where(
                func.lower(HistoriqueLivraison.statut_colis) == normalized
            )

        total = self.db.scalar(count_stmt) or 0
        column = self.SORT_COLUMNS[sort_by]
        order_expr = desc(column) if descending else asc(column)
        stmt = stmt.order_by(order_expr)
        if column is not HistoriqueLivraison.id:
            tie_breaker = (
                desc(HistoriqueLivraison.id)
                if descending
                else asc(HistoriqueLivraison.id)
            )
            stmt = stmt.order_by(tie_breaker)
        stmt = stmt.offset(offset).limit(limit)
        items = list(self.db.scalars(stmt).all())
        return items, total

    def list_all_by_colis(self, colis_id: int) -> list[HistoriqueLivraison]:
        stmt = (
            select(HistoriqueLivraison)
            .where(HistoriqueLivraison.colis_id == colis_id)
            .order_by(
                asc(HistoriqueLivraison.date_changement),
                asc(HistoriqueLivraison.id),
            )
        )
        return list(self.db.scalars(stmt).all())

    def create(self, historique: HistoriqueLivraison) -> HistoriqueLivraison:
        self.db.add(historique)
        self.db.flush()
        self.db.refresh(historique)
        return historique
