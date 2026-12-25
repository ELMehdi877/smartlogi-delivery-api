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
from app.modules.destinataires.mapper import to_entity
from app.modules.destinataires.models import Destinataire
from app.modules.destinataires.repository import DestinataireRepository
from app.modules.destinataires.schemas import DestinataireCreate, DestinataireUpdate

logger = logging.getLogger("app.modules.destinataires")


class DestinataireService:
    """Logique métier et gestion transactionnelle pour les destinataires."""

    NON_NULLABLE_FIELDS = {"nom", "prenom", "email", "telephone", "adresse"}

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = DestinataireRepository(db)

    def get_destinataire(self, destinataire_id: int) -> Destinataire:
        destinataire = self.repo.get_by_id(destinataire_id)
        if destinataire is None:
            raise EntityNotFoundError(
                f"Destinataire avec l'id {destinataire_id} introuvable"
            )
        return destinataire

    def list_destinataires(
        self,
        params: PageParams,
        search: str | None = None,
    ) -> tuple[list[Destinataire], int]:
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

    def create_destinataire(self, payload: DestinataireCreate) -> Destinataire:
        if self.repo.get_by_email(payload.email) is not None:
            raise ConflictError(
                f"Un destinataire avec l'email '{payload.email}' existe déjà"
            )

        destinataire = to_entity(payload)
        try:
            created = self.repo.create(destinataire)
            self.db.commit()
            self.db.refresh(created)
            logger.info("Destinataire créé: id=%s", created.id)
            return created
        except IntegrityError as exc:
            self.db.rollback()
            if get_pgcode(exc) == "23505":
                raise ConflictError(
                    f"Un destinataire avec l'email '{payload.email}' existe déjà"
                ) from exc
            raise

    def update_destinataire(
        self, destinataire_id: int, payload: DestinataireUpdate
    ) -> Destinataire:
        destinataire = self.get_destinataire(destinataire_id)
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
            return destinataire

        if "email" in data:
            existing = self.repo.get_by_email(data["email"])
            if existing is not None and existing.id != destinataire.id:
                raise ConflictError(
                    f"Un destinataire avec l'email '{data['email']}' existe déjà"
                )

        try:
            updated = self.repo.update(destinataire, data)
            self.db.commit()
            self.db.refresh(updated)
            logger.info("Destinataire mis à jour: id=%s", updated.id)
            return updated
        except IntegrityError as exc:
            self.db.rollback()
            if get_pgcode(exc) == "23505":
                email = data.get("email", destinataire.email)
                raise ConflictError(
                    f"Un destinataire avec l'email '{email}' existe déjà"
                ) from exc
            raise

    def delete_destinataire(self, destinataire_id: int) -> None:
        destinataire = self.get_destinataire(destinataire_id)
        try:
            self.repo.delete(destinataire)
            self.db.commit()
            logger.info("Destinataire supprimé: id=%s", destinataire_id)
        except IntegrityError as exc:
            self.db.rollback()
            if get_pgcode(exc) in {"23001", "23503"}:
                raise ConflictError(
                    f"Impossible de supprimer le destinataire {destinataire_id} "
                    "car il est référencé par d'autres enregistrements"
                ) from exc
            raise
