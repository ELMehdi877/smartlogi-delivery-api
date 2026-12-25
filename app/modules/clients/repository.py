from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session

from app.modules.clients.models import ClientExpediteur


class ClientRepository:
    """Accès aux données PostgreSQL pour l'entité ClientExpediteur."""

    SORT_COLUMNS = {
        "id": ClientExpediteur.id,
        "nom": ClientExpediteur.nom,
        "prenom": ClientExpediteur.prenom,
        "email": ClientExpediteur.email,
        "created_at": ClientExpediteur.created_at,
        "updated_at": ClientExpediteur.updated_at,
    }

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, client_id: int) -> ClientExpediteur | None:
        return self.db.get(ClientExpediteur, client_id)

    def get_by_email(self, email: str) -> ClientExpediteur | None:
        stmt = select(ClientExpediteur).where(
            func.lower(ClientExpediteur.email) == email.lower()
        )
        return self.db.scalar(stmt)

    def list_paginated(
        self,
        offset: int = 0,
        limit: int = 20,
        sort_by: str = "id",
        descending: bool = False,
        search: str | None = None,
    ) -> tuple[list[ClientExpediteur], int]:
        count_stmt = select(func.count()).select_from(ClientExpediteur)
        stmt = select(ClientExpediteur)

        if search is not None and search.strip():
            escaped = (
                search.strip()
                .replace("\\", "\\\\")
                .replace("%", "\\%")
                .replace("_", "\\_")
            )
            pattern = f"%{escaped}%"
            condition = or_(
                ClientExpediteur.nom.ilike(pattern, escape="\\"),
                ClientExpediteur.prenom.ilike(pattern, escape="\\"),
                ClientExpediteur.email.ilike(pattern, escape="\\"),
                ClientExpediteur.telephone.ilike(pattern, escape="\\"),
                ClientExpediteur.adresse.ilike(pattern, escape="\\"),
            )
            count_stmt = count_stmt.where(condition)
            stmt = stmt.where(condition)

        total = self.db.scalar(count_stmt) or 0
        column = self.SORT_COLUMNS[sort_by]
        order_expr = desc(column) if descending else asc(column)
        stmt = stmt.order_by(order_expr)
        if column is not ClientExpediteur.id:
            stmt = stmt.order_by(asc(ClientExpediteur.id))
        stmt = stmt.offset(offset).limit(limit)
        items = list(self.db.scalars(stmt).all())
        return items, total

    def create(self, client: ClientExpediteur) -> ClientExpediteur:
        self.db.add(client)
        self.db.flush()
        self.db.refresh(client)
        return client

    def update(self, client: ClientExpediteur, data: dict[str, object]) -> ClientExpediteur:
        for field, value in data.items():
            setattr(client, field, value)
        self.db.flush()
        self.db.refresh(client)
        return client

    def delete(self, client: ClientExpediteur) -> None:
        self.db.delete(client)
        self.db.flush()
