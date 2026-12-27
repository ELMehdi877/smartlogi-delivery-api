from sqlalchemy.orm import Session

from app.core.exceptions import (
    BusinessRuleError,
    EntityNotFoundError,
    ForbiddenError,
)
from app.core.pagination import PageParams, SortOrder
from app.modules.auth.models import RoleUtilisateur, Utilisateur
from app.modules.colis.repository import ColisRepository
from app.modules.historique.models import HistoriqueLivraison
from app.modules.historique.repository import HistoriqueRepository


class HistoriqueService:
    """Logique de consultation de l'historique de livraison."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = HistoriqueRepository(db)
        self.colis_repo = ColisRepository(db)

    def get_historique(self, historique_id: int) -> HistoriqueLivraison:
        entry = self.repo.get_by_id(historique_id)
        if entry is None:
            raise EntityNotFoundError(
                f"Historique avec l'id {historique_id} introuvable"
            )
        return entry

    def list_historiques(
        self,
        params: PageParams,
        colis_id: int | None = None,
        statut_colis: str | None = None,
    ) -> tuple[list[HistoriqueLivraison], int]:
        sort_by = params.sort_by or "date_changement"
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
            colis_id=colis_id,
            statut_colis=statut_colis,
        )

    def list_by_colis(
        self,
        colis_id: int,
        params: PageParams,
        current_user: Utilisateur | None = None,
    ) -> tuple[list[HistoriqueLivraison], int]:
        colis = self.colis_repo.get_by_id(colis_id)
        if colis is None:
            raise EntityNotFoundError(f"Colis avec l'id {colis_id} introuvable")

        if current_user is not None:
            if current_user.role == RoleUtilisateur.LIVREUR and (
                current_user.livreur_id is None
                or colis.livreur_id != current_user.livreur_id
            ):
                raise ForbiddenError("Accès refusé : ce colis ne vous est pas assigné")
            if current_user.role == RoleUtilisateur.CLIENT_EXPEDITEUR and (
                current_user.client_id is None
                or colis.client_id != current_user.client_id
            ):
                raise ForbiddenError("Accès refusé : ce colis ne vous appartient pas")

        return self.list_historiques(params=params, colis_id=colis_id)
