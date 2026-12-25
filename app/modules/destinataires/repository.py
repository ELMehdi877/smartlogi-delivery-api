from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session

from app.modules.destinataires.models import Destinataire


class DestinataireRepository:
    """Accès aux données PostgreSQL pour l'entité Destinataire."""

    SORT_COLUMNS = {
        "id": Destinataire.id,
        "nom": Destinataire.nom,
        "prenom": Destinataire.prenom,
        "email": Destinataire.email,
        "created_at": Destinataire.created_at,
        "updated_at": Destinataire.updated_at,
    }

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, destinataire_id: int) -> Destinataire | None:
        return self.db.get(Destinataire, destinataire_id)

    def get_by_email(self, email: str) -> Destinataire | None:
        stmt = select(Destinataire).where(
            func.lower(Destinataire.email) == email.lower()
        )
        return self.db.scalar(stmt)

    def list_paginated(
        self,
        offset: int = 0,
        limit: int = 20,
        sort_by: str = "id",
        descending: bool = False,
        search: str | None = None,
    ) -> tuple[list[Destinataire], int]:
        count_stmt = select(func.count()).select_from(Destinataire)
        stmt = select(Destinataire)

        if search is not None and search.strip():
            escaped = (
                search.strip()
                .replace("\\", "\\\\")
                .replace("%", "\\%")
                .replace("_", "\\_")
            )
            pattern = f"%{escaped}%"
            condition = or_(
                Destinataire.nom.ilike(pattern, escape="\\"),
                Destinataire.prenom.ilike(pattern, escape="\\"),
                Destinataire.email.ilike(pattern, escape="\\"),
                Destinataire.telephone.ilike(pattern, escape="\\"),
                Destinataire.adresse.ilike(pattern, escape="\\"),
            )
            count_stmt = count_stmt.where(condition)
            stmt = stmt.where(condition)

        total = self.db.scalar(count_stmt) or 0
        column = self.SORT_COLUMNS[sort_by]
        order_expr = desc(column) if descending else asc(column)
        stmt = stmt.order_by(order_expr)
        if column is not Destinataire.id:
            stmt = stmt.order_by(asc(Destinataire.id))
        stmt = stmt.offset(offset).limit(limit)
        items = list(self.db.scalars(stmt).all())
        return items, total

    def create(self, destinataire: Destinataire) -> Destinataire:
        self.db.add(destinataire)
        self.db.flush()
        self.db.refresh(destinataire)
        return destinataire

    def update(
        self, destinataire: Destinataire, data: dict[str, object]
    ) -> Destinataire:
        for field, value in data.items():
            setattr(destinataire, field, value)
        self.db.flush()
        self.db.refresh(destinataire)
        return destinataire

    def delete(self, destinataire: Destinataire) -> None:
        self.db.delete(destinataire)
        self.db.flush()
