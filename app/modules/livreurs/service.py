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
from app.modules.livreurs.mapper import to_entity
from app.modules.livreurs.models import Livreur
from app.modules.livreurs.repository import LivreurRepository
from app.modules.livreurs.schemas import LivreurCreate, LivreurUpdate
from app.modules.zones.repository import ZoneRepository

logger = logging.getLogger("app.modules.livreurs")


class LivreurService:
    """Logique métier et gestion transactionnelle pour les livreurs."""

    NON_NULLABLE_FIELDS = {"nom", "prenom", "email", "telephone", "adresse", "vehicule"}

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = LivreurRepository(db)
        self.zone_repo = ZoneRepository(db)

    def _ensure_zone_exists(self, zone_id: int) -> None:
        if self.zone_repo.get_by_id(zone_id) is None:
            raise EntityNotFoundError(f"Zone avec l'id {zone_id} introuvable")

    def get_livreur(self, livreur_id: int) -> Livreur:
        livreur = self.repo.get_by_id(livreur_id)
        if livreur is None:
            raise EntityNotFoundError(f"Livreur avec l'id {livreur_id} introuvable")
        return livreur

    def list_livreurs(
        self,
        params: PageParams,
        zone_id: int | None = None,
        search: str | None = None,
    ) -> tuple[list[Livreur], int]:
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
            zone_id=zone_id,
            search=search,
        )

    def create_livreur(self, payload: LivreurCreate) -> Livreur:
        if self.repo.get_by_email(payload.email) is not None:
            raise ConflictError(f"Un livreur avec l'email '{payload.email}' existe déjà")

        if payload.zone_id is not None:
            self._ensure_zone_exists(payload.zone_id)

        livreur = to_entity(payload)
        try:
            created = self.repo.create(livreur)
            self.db.commit()
            self.db.refresh(created)
            logger.info(
                "Livreur créé: id=%s zone_id=%s",
                created.id,
                created.zone_id,
            )
            return created
        except IntegrityError as exc:
            self.db.rollback()
            pgcode = get_pgcode(exc)
            if pgcode == "23505":
                raise ConflictError(
                    f"Un livreur avec l'email '{payload.email}' existe déjà"
                ) from exc
            if pgcode == "23503":
                raise EntityNotFoundError(
                    f"Zone avec l'id {payload.zone_id} introuvable"
                ) from exc
            raise

    def update_livreur(self, livreur_id: int, payload: LivreurUpdate) -> Livreur:
        livreur = self.get_livreur(livreur_id)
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
            return livreur

        if "email" in data:
            existing = self.repo.get_by_email(data["email"])
            if existing is not None and existing.id != livreur.id:
                raise ConflictError(
                    f"Un livreur avec l'email '{data['email']}' existe déjà"
                )

        if data.get("zone_id") is not None:
            self._ensure_zone_exists(data["zone_id"])

        try:
            updated = self.repo.update(livreur, data)
            self.db.commit()
            self.db.refresh(updated)
            logger.info(
                "Livreur mis à jour: id=%s zone_id=%s",
                updated.id,
                updated.zone_id,
            )
            return updated
        except IntegrityError as exc:
            self.db.rollback()
            pgcode = get_pgcode(exc)
            if pgcode == "23505":
                raise ConflictError(
                    f"Un livreur avec l'email '{data.get('email', livreur.email)}' existe déjà"
                ) from exc
            if pgcode == "23503":
                raise EntityNotFoundError(
                    f"Zone avec l'id {data.get('zone_id')} introuvable"
                ) from exc
            raise

    def delete_livreur(self, livreur_id: int) -> None:
        livreur = self.get_livreur(livreur_id)
        try:
            self.repo.delete(livreur)
            self.db.commit()
            logger.info("Livreur supprimé: id=%s", livreur_id)
        except IntegrityError as exc:
            self.db.rollback()
            if get_pgcode(exc) in {"23001", "23503"}:
                raise ConflictError(
                    f"Impossible de supprimer le livreur {livreur_id} "
                    "car il est référencé par d'autres enregistrements"
                ) from exc
            raise
