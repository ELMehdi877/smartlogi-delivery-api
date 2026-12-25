import logging

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_pgcode
from app.core.exceptions import (
    BusinessRuleError,
    ConflictError,
    EntityNotFoundError,
)
from app.core.pagination import PageParams, SortOrder
from app.modules.clients.mapper import to_entity
from app.modules.clients.models import ClientExpediteur
from app.modules.clients.repository import ClientRepository
from app.modules.clients.schemas import ClientCreate, ClientUpdate

logger = logging.getLogger("app.modules.clients")


class ClientService:
    """Logique métier et gestion transactionnelle pour les clients expéditeurs."""

    NON_NULLABLE_FIELDS = {"nom", "prenom", "email", "telephone", "adresse"}

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = ClientRepository(db)

    def get_client(self, client_id: int) -> ClientExpediteur:
        client = self.repo.get_by_id(client_id)
        if client is None:
            raise EntityNotFoundError(f"Client avec l'id {client_id} introuvable")
        return client

    def list_clients(
        self,
        params: PageParams,
        search: str | None = None,
    ) -> tuple[list[ClientExpediteur], int]:
        sort_by = params.sort_by or "id"
        if sort_by not in self.repo.SORT_COLUMNS:
            allowed = ", ".join(sorted(self.repo.SORT_COLUMNS))
            raise BusinessRuleError(
                f"Champ de tri '{sort_by}' invalide. Champs autorisés : {allowed}"
            )
        return self.repo.list_paginated(
            offset=params.offset,
            limit=params.size,
            sort_by=sort_by,
            descending=params.order == SortOrder.DESC,
            search=search,
        )

    def create_client(self, payload: ClientCreate) -> ClientExpediteur:
        if self.repo.get_by_email(payload.email) is not None:
            raise ConflictError(f"Un client avec l'email '{payload.email}' existe déjà")

        client = to_entity(payload)
        try:
            created = self.repo.create(client)
            self.db.commit()
            self.db.refresh(created)
            logger.info("Client créé: id=%s", created.id)
            return created
        except IntegrityError as exc:
            self.db.rollback()
            if get_pgcode(exc) == "23505":
                raise ConflictError(
                    f"Un client avec l'email '{payload.email}' existe déjà"
                ) from exc
            raise

    def update_client(self, client_id: int, payload: ClientUpdate) -> ClientExpediteur:
        client = self.get_client(client_id)
        data = payload.model_dump(exclude_unset=True)

        null_fields = [
            field
            for field, value in data.items()
            if value is None and field in self.NON_NULLABLE_FIELDS
        ]
        if null_fields:
            raise BusinessRuleError(
                f"Les champs suivants ne peuvent pas être nuls : {', '.join(null_fields)}"
            )

        if not data:
            return client

        if "email" in data:
            existing = self.repo.get_by_email(data["email"])
            if existing is not None and existing.id != client.id:
                raise ConflictError(
                    f"Un client avec l'email '{data['email']}' existe déjà"
                )

        try:
            updated = self.repo.update(client, data)
            self.db.commit()
            self.db.refresh(updated)
            logger.info("Client mis à jour: id=%s", updated.id)
            return updated
        except IntegrityError as exc:
            self.db.rollback()
            if get_pgcode(exc) == "23505":
                raise ConflictError(
                    f"Un client avec l'email '{data.get('email', client.email)}' existe déjà"
                ) from exc
            raise

    def delete_client(self, client_id: int) -> None:
        client = self.get_client(client_id)
        try:
            self.repo.delete(client)
            self.db.commit()
            logger.info("Client supprimé: id=%s", client_id)
        except IntegrityError as exc:
            self.db.rollback()
            if get_pgcode(exc) in {"23001", "23503"}:
                raise ConflictError(
                    f"Impossible de supprimer le client {client_id} "
                    "car il est référencé par d'autres enregistrements"
                ) from exc
            raise
