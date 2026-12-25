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
from app.modules.zones.mapper import to_entity
from app.modules.zones.models import Zone
from app.modules.zones.repository import ZoneRepository
from app.modules.zones.schemas import ZoneCreate, ZoneUpdate

logger = logging.getLogger("app.modules.zones")


class ZoneService:
    """Logique métier et gestion transactionnelle pour les zones."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = ZoneRepository(db)

    def get_zone(self, zone_id: int) -> Zone:
        zone = self.repo.get_by_id(zone_id)
        if zone is None:
            raise EntityNotFoundError(f"Zone avec l'id {zone_id} introuvable")
        return zone

    def list_zones(
        self,
        params: PageParams,
        search: str | None = None,
    ) -> tuple[list[Zone], int]:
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

    def create_zone(self, payload: ZoneCreate) -> Zone:
        if self.repo.get_by_nom(payload.nom) is not None:
            raise ConflictError(f"Une zone nommée '{payload.nom}' existe déjà")

        zone = to_entity(payload)
        try:
            created = self.repo.create(zone)
            self.db.commit()
            self.db.refresh(created)
            logger.info("Zone créée: id=%s", created.id)
            return created
        except IntegrityError as exc:
            self.db.rollback()
            if get_pgcode(exc) == "23505":
                raise ConflictError(
                    f"Une zone nommée '{payload.nom}' existe déjà"
                ) from exc
            raise

    def update_zone(self, zone_id: int, payload: ZoneUpdate) -> Zone:
        zone = self.get_zone(zone_id)
        data = payload.model_dump(exclude_unset=True)

        null_fields = [field for field, value in data.items() if value is None]
        if null_fields:
            raise BusinessRuleError(
                f"Les champs suivants ne peuvent pas être nuls : {', '.join(null_fields)}"
            )

        if not data:
            return zone

        if "nom" in data:
            existing = self.repo.get_by_nom(data["nom"])
            if existing is not None and existing.id != zone.id:
                raise ConflictError(f"Une zone nommée '{data['nom']}' existe déjà")

        try:
            updated = self.repo.update(zone, data)
            self.db.commit()
            self.db.refresh(updated)
            logger.info("Zone mise à jour: id=%s", updated.id)
            return updated
        except IntegrityError as exc:
            self.db.rollback()
            if get_pgcode(exc) == "23505":
                raise ConflictError(
                    f"Une zone nommée '{data.get('nom', zone.nom)}' existe déjà"
                ) from exc
            raise

    def delete_zone(self, zone_id: int) -> None:
        zone = self.get_zone(zone_id)
        try:
            self.repo.delete(zone)
            self.db.commit()
            logger.info("Zone supprimée: id=%s", zone_id)
        except IntegrityError as exc:
            self.db.rollback()
            if get_pgcode(exc) in {"23001", "23503"}:
                raise ConflictError(
                    f"Impossible de supprimer la zone {zone_id} "
                    "car elle est référencée par des colis"
                ) from exc
            raise
