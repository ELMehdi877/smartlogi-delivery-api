import logging

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_pgcode
from app.core.exceptions import (
    BusinessRuleError,
    ConflictError,
    EntityNotFoundError,
    ForbiddenError,
)
from app.core.pagination import PageParams, SortOrder
from app.modules.auth.models import RoleUtilisateur, Utilisateur
from app.modules.clients.repository import ClientRepository
from app.modules.colis.mapper import to_entity
from app.modules.colis.models import Colis, StatutColis
from app.modules.colis.repository import ColisRepository
from app.modules.colis.schemas import (
    ColisAssignRequest,
    ColisCreate,
    ColisStatutUpdate,
    ColisUpdate,
)
from app.modules.destinataires.repository import DestinataireRepository
from app.modules.historique.mapper import to_entity as to_historique_entity
from app.modules.historique.models import HistoriqueLivraison
from app.modules.historique.repository import HistoriqueRepository
from app.modules.livreurs.repository import LivreurRepository
from app.modules.zones.models import Zone
from app.modules.zones.repository import ZoneRepository

logger = logging.getLogger("app.modules.colis")


class ColisService:
    """Logique métier, contrôle de propriété et transactions pour les colis."""

    NON_NULLABLE_FIELDS = {
        "description",
        "poids",
        "priorite",
        "ville_destination",
        "client_id",
        "destinataire_id",
        "zone_id",
    }

    ALLOWED_TRANSITIONS: dict[StatutColis, set[StatutColis]] = {
        StatutColis.CREE: {StatutColis.COLLECTE},
        StatutColis.COLLECTE: {StatutColis.EN_STOCK},
        StatutColis.EN_STOCK: {StatutColis.EN_TRANSIT},
        StatutColis.EN_TRANSIT: {StatutColis.LIVRE},
        StatutColis.LIVRE: set(),
    }

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = ColisRepository(db)
        self.client_repo = ClientRepository(db)
        self.destinataire_repo = DestinataireRepository(db)
        self.zone_repo = ZoneRepository(db)
        self.livreur_repo = LivreurRepository(db)
        self.historique_repo = HistoriqueRepository(db)

    def _ensure_client_exists(self, client_id: int) -> None:
        if self.client_repo.get_by_id(client_id) is None:
            raise EntityNotFoundError(f"Client avec l'id {client_id} introuvable")

    def _ensure_destinataire_exists(self, destinataire_id: int) -> None:
        if self.destinataire_repo.get_by_id(destinataire_id) is None:
            raise EntityNotFoundError(
                f"Destinataire avec l'id {destinataire_id} introuvable"
            )

    def _ensure_zone_exists(self, zone_id: int) -> None:
        if self.zone_repo.get_by_id(zone_id) is None:
            raise EntityNotFoundError(f"Zone avec l'id {zone_id} introuvable")

    def _ensure_livreur_exists(self, livreur_id: int) -> None:
        if self.livreur_repo.get_by_id(livreur_id) is None:
            raise EntityNotFoundError(f"Livreur avec l'id {livreur_id} introuvable")

    def _check_colis_access(
        self,
        colis: Colis,
        current_user: Utilisateur | None,
    ) -> None:
        """Vérifie la propriété (client) ou l'assignation (livreur) sur un colis."""
        if current_user is None or current_user.role == RoleUtilisateur.GESTIONNAIRE:
            return
        if current_user.role == RoleUtilisateur.LIVREUR:
            if (
                current_user.livreur_id is None
                or colis.livreur_id != current_user.livreur_id
            ):
                raise ForbiddenError("Accès refusé : ce colis ne vous est pas assigné")
            return
        if current_user.role == RoleUtilisateur.CLIENT_EXPEDITEUR:
            if (
                current_user.client_id is None
                or colis.client_id != current_user.client_id
            ):
                raise ForbiddenError("Accès refusé : ce colis ne vous appartient pas")

    def get_colis(
        self,
        colis_id: int,
        current_user: Utilisateur | None = None,
    ) -> Colis:
        colis = self.repo.get_by_id(colis_id)
        if colis is None:
            raise EntityNotFoundError(f"Colis avec l'id {colis_id} introuvable")
        self._check_colis_access(colis, current_user)
        return colis

    def get_suivi(
        self,
        colis_id: int,
        current_user: Utilisateur | None = None,
    ) -> tuple[Colis, Zone, list[HistoriqueLivraison]]:
        colis = self.get_colis(colis_id, current_user=current_user)
        zone = self.zone_repo.get_by_id(colis.zone_id)
        if zone is None:
            raise EntityNotFoundError(f"Zone avec l'id {colis.zone_id} introuvable")
        historiques = self.historique_repo.list_all_by_colis(colis_id)
        return colis, zone, historiques

    def list_colis(
        self,
        params: PageParams,
        statut: StatutColis | None = None,
        priorite: str | None = None,
        ville_destination: str | None = None,
        zone_id: int | None = None,
        livreur_id: int | None = None,
        client_id: int | None = None,
        destinataire_id: int | None = None,
        search: str | None = None,
        current_user: Utilisateur | None = None,
    ) -> tuple[list[Colis], int]:
        if current_user is not None:
            if current_user.role == RoleUtilisateur.LIVREUR:
                if current_user.livreur_id is None:
                    raise ForbiddenError("Aucun profil livreur associé à ce compte")
                if livreur_id is not None and livreur_id != current_user.livreur_id:
                    raise ForbiddenError(
                        "Accès refusé : vous ne pouvez consulter que vos colis assignés"
                    )
                livreur_id = current_user.livreur_id
            elif current_user.role == RoleUtilisateur.CLIENT_EXPEDITEUR:
                if current_user.client_id is None:
                    raise ForbiddenError("Aucun profil client associé à ce compte")
                if client_id is not None and client_id != current_user.client_id:
                    raise ForbiddenError(
                        "Accès refusé : vous ne pouvez consulter que vos propres colis"
                    )
                client_id = current_user.client_id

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
            statut=statut,
            priorite=priorite,
            ville_destination=ville_destination,
            zone_id=zone_id,
            livreur_id=livreur_id,
            client_id=client_id,
            destinataire_id=destinataire_id,
            search=search,
        )

    def create_colis(
        self,
        payload: ColisCreate,
        current_user: Utilisateur | None = None,
    ) -> Colis:
        resolved_client_id = payload.client_id
        if current_user is not None and current_user.role == RoleUtilisateur.CLIENT_EXPEDITEUR:
            if current_user.client_id is None:
                raise ForbiddenError("Aucun profil client associé à ce compte")
            if payload.client_id is not None and payload.client_id != current_user.client_id:
                raise ForbiddenError(
                    "Accès refusé : vous ne pouvez créer un colis que pour votre compte"
                )
            if payload.livreur_id is not None:
                raise ForbiddenError(
                    "Accès refusé : seul un gestionnaire peut assigner un livreur"
                )
            resolved_client_id = current_user.client_id

        if resolved_client_id is None:
            raise BusinessRuleError("Le champ client_id est obligatoire")

        self._ensure_client_exists(resolved_client_id)
        self._ensure_destinataire_exists(payload.destinataire_id)
        self._ensure_zone_exists(payload.zone_id)
        if payload.livreur_id is not None:
            self._ensure_livreur_exists(payload.livreur_id)

        colis = to_entity(payload, client_id=resolved_client_id)
        try:
            created = self.repo.create(colis)
            self.historique_repo.create(
                to_historique_entity(
                    colis_id=created.id,
                    statut_colis=created.statut.value,
                    commentaire="Colis créé",
                )
            )
            self.db.commit()
            self.db.refresh(created)
            logger.info(
                "Colis créé: id=%s statut=%s zone_id=%s livreur_id=%s",
                created.id,
                created.statut.value,
                created.zone_id,
                created.livreur_id,
            )
            return created
        except IntegrityError as exc:
            self.db.rollback()
            pgcode = get_pgcode(exc)
            if pgcode == "23503":
                raise EntityNotFoundError(
                    "Une ressource référencée (client, destinataire, "
                    "zone ou livreur) est introuvable"
                ) from exc
            if pgcode == "23514":
                raise BusinessRuleError(
                    "Le poids du colis doit être strictement positif"
                ) from exc
            raise

    def update_colis(self, colis_id: int, payload: ColisUpdate) -> Colis:
        colis = self.get_colis(colis_id)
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
            return colis

        if "client_id" in data:
            self._ensure_client_exists(data["client_id"])
        if "destinataire_id" in data:
            self._ensure_destinataire_exists(data["destinataire_id"])
        if "zone_id" in data:
            self._ensure_zone_exists(data["zone_id"])
        if data.get("livreur_id") is not None:
            self._ensure_livreur_exists(data["livreur_id"])

        try:
            updated = self.repo.update(colis, data)
            self.db.commit()
            self.db.refresh(updated)
            return updated
        except IntegrityError as exc:
            self.db.rollback()
            pgcode = get_pgcode(exc)
            if pgcode == "23503":
                raise EntityNotFoundError(
                    "Une ressource référencée (client, destinataire, "
                    "zone ou livreur) est introuvable"
                ) from exc
            if pgcode == "23514":
                raise BusinessRuleError(
                    "Le poids du colis doit être strictement positif"
                ) from exc
            raise

    def change_statut(
        self,
        colis_id: int,
        payload: ColisStatutUpdate,
        current_user: Utilisateur | None = None,
    ) -> Colis:
        colis = self.get_colis(colis_id, current_user=current_user)
        if payload.statut == colis.statut:
            raise BusinessRuleError(
                f"Le colis {colis_id} est déjà au statut '{colis.statut.value}'"
            )

        allowed = self.ALLOWED_TRANSITIONS[colis.statut]
        if payload.statut not in allowed:
            allowed_labels = (
                ", ".join(s.value for s in sorted(allowed, key=lambda s: s.value))
                or "aucune"
            )
            raise BusinessRuleError(
                f"Transition invalide de '{colis.statut.value}' vers '{payload.statut.value}'. "
                f"Transitions autorisées : {allowed_labels}"
            )

        try:
            previous_statut = colis.statut
            updated = self.repo.update(colis, {"statut": payload.statut})
            self.historique_repo.create(
                to_historique_entity(
                    colis_id=updated.id,
                    statut_colis=payload.statut.value,
                    commentaire=payload.commentaire,
                )
            )
            self.db.commit()
            self.db.refresh(updated)
            logger.info(
                "Statut colis modifié: id=%s %s -> %s",
                updated.id,
                previous_statut.value,
                updated.statut.value,
            )
            return updated
        except IntegrityError as exc:
            self.db.rollback()
            if get_pgcode(exc) == "23505":
                raise ConflictError("Conflit lors de la mise à jour du statut") from exc
            raise

    def assign_livreur(self, colis_id: int, payload: ColisAssignRequest) -> Colis:
        colis = self.get_colis(colis_id)
        if colis.statut == StatutColis.LIVRE:
            raise BusinessRuleError(
                f"Impossible d'assigner un livreur au colis {colis_id} car il est déjà livré"
            )

        livreur = self.livreur_repo.get_by_id(payload.livreur_id)
        if livreur is None:
            raise EntityNotFoundError(
                f"Livreur avec l'id {payload.livreur_id} introuvable"
            )

        if livreur.zone_id is None:
            raise BusinessRuleError(
                f"Le livreur {livreur.id} n'est rattaché à aucune zone et ne peut pas "
                f"être assigné au colis {colis_id} (zone {colis.zone_id})"
            )

        if livreur.zone_id != colis.zone_id:
            raise BusinessRuleError(
                f"Le livreur {livreur.id} appartient à la zone {livreur.zone_id}, "
                f"incompatible avec la zone {colis.zone_id} du colis {colis_id}"
            )

        try:
            updated = self.repo.update(colis, {"livreur_id": livreur.id})
            self.db.commit()
            self.db.refresh(updated)
            logger.info(
                "Colis assigné: id=%s livreur_id=%s zone_id=%s",
                updated.id,
                livreur.id,
                updated.zone_id,
            )
            return updated
        except IntegrityError as exc:
            self.db.rollback()
            if get_pgcode(exc) == "23503":
                raise EntityNotFoundError(
                    f"Livreur avec l'id {payload.livreur_id} introuvable"
                ) from exc
            raise

    def delete_colis(self, colis_id: int) -> None:
        colis = self.get_colis(colis_id)
        try:
            self.repo.delete(colis)
            self.db.commit()
            logger.info("Colis supprimé: id=%s", colis_id)
        except IntegrityError as exc:
            self.db.rollback()
            if get_pgcode(exc) in {"23001", "23503"}:
                raise ConflictError(
                    f"Impossible de supprimer le colis {colis_id} car il est référencé"
                ) from exc
            raise
