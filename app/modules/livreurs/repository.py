from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session

from app.modules.livreurs.models import Livreur


class LivreurRepository:
    """Accès aux données PostgreSQL pour l'entité Livreur."""

    SORT_COLUMNS = {
        "id": Livreur.id,
        "nom": Livreur.nom,
        "prenom": Livreur.prenom,
        "email": Livreur.email,
        "vehicule": Livreur.vehicule,
        "zone_id": Livreur.zone_id,
        "created_at": Livreur.created_at,
        "updated_at": Livreur.updated_at,
    }

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, livreur_id: int) -> Livreur | None:
        return self.db.get(Livreur, livreur_id)

    def get_by_email(self, email: str) -> Livreur | None:
        stmt = select(Livreur).where(func.lower(Livreur.email) == email.lower())
        return self.db.scalar(stmt)

    def list_paginated(
        self,
        offset: int = 0,
        limit: int = 20,
        sort_by: str = "id",
        descending: bool = False,
        zone_id: int | None = None,
        search: str | None = None,
    ) -> tuple[list[Livreur], int]:
        count_stmt = select(func.count()).select_from(Livreur)
        stmt = select(Livreur)

        if zone_id is not None:
            count_stmt = count_stmt.where(Livreur.zone_id == zone_id)
            stmt = stmt.where(Livreur.zone_id == zone_id)

        if search is not None and search.strip():
            escaped = (
                search.strip()
                .replace("\\", "\\\\")
                .replace("%", "\\%")
                .replace("_", "\\_")
            )
            pattern = f"%{escaped}%"
            condition = or_(
                Livreur.nom.ilike(pattern, escape="\\"),
                Livreur.prenom.ilike(pattern, escape="\\"),
                Livreur.email.ilike(pattern, escape="\\"),
                Livreur.telephone.ilike(pattern, escape="\\"),
                Livreur.adresse.ilike(pattern, escape="\\"),
                Livreur.vehicule.ilike(pattern, escape="\\"),
            )
            count_stmt = count_stmt.where(condition)
            stmt = stmt.where(condition)

        total = self.db.scalar(count_stmt) or 0
        column = self.SORT_COLUMNS[sort_by]
        order_expr = desc(column) if descending else asc(column)
        stmt = stmt.order_by(order_expr)
        if column is not Livreur.id:
            stmt = stmt.order_by(asc(Livreur.id))
        stmt = stmt.offset(offset).limit(limit)
        items = list(self.db.scalars(stmt).all())
        return items, total

    def create(self, livreur: Livreur) -> Livreur:
        self.db.add(livreur)
        self.db.flush()
        self.db.refresh(livreur)
        return livreur

    def update(self, livreur: Livreur, data: dict[str, object]) -> Livreur:
        for field, value in data.items():
            setattr(livreur, field, value)
        self.db.flush()
        self.db.refresh(livreur)
        return livreur

    def delete(self, livreur: Livreur) -> None:
        self.db.delete(livreur)
        self.db.flush()
