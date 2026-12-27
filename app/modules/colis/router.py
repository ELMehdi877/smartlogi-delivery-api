from fastapi import APIRouter, Depends, Path, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.pagination import PagedResponse, PageParams, get_page_params
from app.modules.auth.dependencies import require_roles
from app.modules.auth.models import RoleUtilisateur, Utilisateur
from app.modules.colis.mapper import (
    to_public_statut_read,
    to_read,
    to_read_list,
    to_suivi_read,
)
from app.modules.colis.models import StatutColis
from app.modules.colis.schemas import (
    ColisAssignRequest,
    ColisCreate,
    ColisPublicStatutRead,
    ColisRead,
    ColisStatutUpdate,
    ColisSuiviRead,
    ColisUpdate,
)
from app.modules.colis.service import ColisService
from app.modules.historique.mapper import to_read_list as to_historique_read_list
from app.modules.historique.schemas import HistoriqueRead
from app.modules.historique.service import HistoriqueService

router = APIRouter(prefix="/colis", tags=["Colis"])
public_router = APIRouter(prefix="/public/colis", tags=["Suivi Public"])

ALL_AUTH_ROLES = (
    RoleUtilisateur.GESTIONNAIRE,
    RoleUtilisateur.LIVREUR,
    RoleUtilisateur.CLIENT_EXPEDITEUR,
)


def get_colis_service(db: Session = Depends(get_db)) -> ColisService:
    return ColisService(db)


def get_historique_service(db: Session = Depends(get_db)) -> HistoriqueService:
    return HistoriqueService(db)


@public_router.get(
    "/{colis_id}/statut",
    response_model=ColisPublicStatutRead,
    summary="Consulter publiquement le statut d'un colis (destinataire sans compte)",
    responses={404: {"description": "Colis introuvable"}},
)
def get_public_colis_statut(
    colis_id: int = Path(..., ge=1, description="Identifiant du colis"),
    service: ColisService = Depends(get_colis_service),
) -> ColisPublicStatutRead:
    colis = service.get_colis(colis_id)
    return to_public_statut_read(colis)


@router.get(
    "",
    response_model=PagedResponse[ColisRead],
    summary="Lister les colis (paginé, triable, filtré selon le rôle)",
    responses={
        400: {"description": "Champ de tri invalide"},
        401: {"description": "Authentification requise"},
        403: {"description": "Accès refusé"},
    },
)
def list_colis(
    statut: StatutColis | None = Query(default=None, description="Filtrer par statut"),
    priorite: str | None = Query(
        default=None,
        max_length=50,
        description="Filtrer par priorité",
    ),
    ville_destination: str | None = Query(
        default=None,
        max_length=100,
        description="Filtrer par ville de destination",
    ),
    zone_id: int | None = Query(default=None, ge=1, description="Filtrer par zone"),
    livreur_id: int | None = Query(
        default=None,
        ge=1,
        description="Filtrer par livreur",
    ),
    client_id: int | None = Query(default=None, ge=1, description="Filtrer par client"),
    destinataire_id: int | None = Query(
        default=None,
        ge=1,
        description="Filtrer par destinataire",
    ),
    search: str | None = Query(
        default=None,
        max_length=100,
        description="Rechercher par description, priorité ou ville de destination",
    ),
    params: PageParams = Depends(get_page_params),
    current_user: Utilisateur = Depends(require_roles(*ALL_AUTH_ROLES)),
    service: ColisService = Depends(get_colis_service),
) -> PagedResponse[ColisRead]:
    items, total = service.list_colis(
        params=params,
        statut=statut,
        priorite=priorite,
        ville_destination=ville_destination,
        zone_id=zone_id,
        livreur_id=livreur_id,
        client_id=client_id,
        destinataire_id=destinataire_id,
        search=search,
        current_user=current_user,
    )
    return PagedResponse[ColisRead].create(
        items=to_read_list(items),
        total=total,
        params=params,
    )


@router.get(
    "/{colis_id}",
    response_model=ColisRead,
    summary="Récupérer un colis par son ID",
    responses={
        401: {"description": "Authentification requise"},
        403: {"description": "Colis non autorisé pour cet utilisateur"},
        404: {"description": "Colis introuvable"},
    },
)
def get_colis(
    colis_id: int = Path(..., ge=1, description="Identifiant du colis"),
    current_user: Utilisateur = Depends(require_roles(*ALL_AUTH_ROLES)),
    service: ColisService = Depends(get_colis_service),
) -> ColisRead:
    colis = service.get_colis(colis_id, current_user=current_user)
    return to_read(colis)


@router.get(
    "/{colis_id}/suivi",
    response_model=ColisSuiviRead,
    summary="Consulter le suivi simplifié d'un colis",
    responses={
        401: {"description": "Authentification requise"},
        403: {"description": "Colis non autorisé pour cet utilisateur"},
        404: {"description": "Colis ou zone introuvable"},
    },
)
def get_colis_suivi(
    colis_id: int = Path(..., ge=1, description="Identifiant du colis"),
    current_user: Utilisateur = Depends(require_roles(*ALL_AUTH_ROLES)),
    service: ColisService = Depends(get_colis_service),
) -> ColisSuiviRead:
    colis, zone, historiques = service.get_suivi(colis_id, current_user=current_user)
    return to_suivi_read(colis, zone, historiques)


@router.get(
    "/{colis_id}/historique",
    response_model=PagedResponse[HistoriqueRead],
    summary="Récupérer l'historique d'un colis",
    responses={
        400: {"description": "Champ de tri invalide"},
        401: {"description": "Authentification requise"},
        403: {"description": "Colis non autorisé pour cet utilisateur"},
        404: {"description": "Colis introuvable"},
    },
)
def list_colis_historique(
    colis_id: int = Path(..., ge=1, description="Identifiant du colis"),
    params: PageParams = Depends(get_page_params),
    current_user: Utilisateur = Depends(require_roles(*ALL_AUTH_ROLES)),
    service: HistoriqueService = Depends(get_historique_service),
) -> PagedResponse[HistoriqueRead]:
    items, total = service.list_by_colis(
        colis_id=colis_id,
        params=params,
        current_user=current_user,
    )
    return PagedResponse[HistoriqueRead].create(
        items=to_historique_read_list(items),
        total=total,
        params=params,
    )


@router.post(
    "",
    response_model=ColisRead,
    status_code=status.HTTP_201_CREATED,
    summary="Créer un nouveau colis",
    responses={
        400: {"description": "Règle métier invalide"},
        401: {"description": "Authentification requise"},
        403: {"description": "Droits insuffisants ou compte client non propriétaire"},
        404: {
            "description": "Client, destinataire, zone ou livreur introuvable",
        },
    },
)
def create_colis(
    payload: ColisCreate,
    current_user: Utilisateur = Depends(
        require_roles(RoleUtilisateur.GESTIONNAIRE, RoleUtilisateur.CLIENT_EXPEDITEUR)
    ),
    service: ColisService = Depends(get_colis_service),
) -> ColisRead:
    colis = service.create_colis(payload, current_user=current_user)
    return to_read(colis)


@router.patch(
    "/{colis_id}",
    response_model=ColisRead,
    summary="Mettre à jour partiellement un colis (hors statut)",
    responses={
        400: {"description": "Champ non nullable fourni à null"},
        401: {"description": "Authentification requise"},
        403: {"description": "Réservé au rôle GESTIONNAIRE"},
        404: {"description": "Colis ou ressource référencée introuvable"},
    },
)
def update_colis(
    payload: ColisUpdate,
    colis_id: int = Path(..., ge=1, description="Identifiant du colis"),
    _: Utilisateur = Depends(require_roles(RoleUtilisateur.GESTIONNAIRE)),
    service: ColisService = Depends(get_colis_service),
) -> ColisRead:
    colis = service.update_colis(colis_id, payload)
    return to_read(colis)


@router.patch(
    "/{colis_id}/statut",
    response_model=ColisRead,
    summary="Changer le statut d'un colis et enregistrer l'historique",
    responses={
        400: {"description": "Transition de statut invalide"},
        401: {"description": "Authentification requise"},
        403: {"description": "Accès refusé ou colis non assigné à ce livreur"},
        404: {"description": "Colis introuvable"},
    },
)
def change_colis_statut(
    payload: ColisStatutUpdate,
    colis_id: int = Path(..., ge=1, description="Identifiant du colis"),
    current_user: Utilisateur = Depends(
        require_roles(RoleUtilisateur.GESTIONNAIRE, RoleUtilisateur.LIVREUR)
    ),
    service: ColisService = Depends(get_colis_service),
) -> ColisRead:
    colis = service.change_statut(colis_id, payload, current_user=current_user)
    return to_read(colis)


@router.patch(
    "/{colis_id}/assigner",
    response_model=ColisRead,
    summary="Assigner un livreur de la même zone à un colis",
    responses={
        400: {
            "description": "Colis déjà livré ou zone du livreur incompatible",
        },
        401: {"description": "Authentification requise"},
        403: {"description": "Réservé au rôle GESTIONNAIRE"},
        404: {"description": "Colis ou livreur introuvable"},
    },
)
def assign_colis_livreur(
    payload: ColisAssignRequest,
    colis_id: int = Path(..., ge=1, description="Identifiant du colis"),
    _: Utilisateur = Depends(require_roles(RoleUtilisateur.GESTIONNAIRE)),
    service: ColisService = Depends(get_colis_service),
) -> ColisRead:
    colis = service.assign_livreur(colis_id, payload)
    return to_read(colis)


@router.delete(
    "/{colis_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Supprimer un colis (et son historique en cascade)",
    responses={
        401: {"description": "Authentification requise"},
        403: {"description": "Réservé au rôle GESTIONNAIRE"},
        404: {"description": "Colis introuvable"},
    },
)
def delete_colis(
    colis_id: int = Path(..., ge=1, description="Identifiant du colis"),
    _: Utilisateur = Depends(require_roles(RoleUtilisateur.GESTIONNAIRE)),
    service: ColisService = Depends(get_colis_service),
) -> None:
    service.delete_colis(colis_id)
