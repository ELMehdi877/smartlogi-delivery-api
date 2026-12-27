from fastapi import APIRouter, Depends, Path, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.pagination import PagedResponse, PageParams, get_page_params
from app.modules.auth.dependencies import require_roles
from app.modules.auth.models import RoleUtilisateur, Utilisateur
from app.modules.destinataires.mapper import to_read, to_read_list
from app.modules.destinataires.schemas import (
    DestinataireCreate,
    DestinataireRead,
    DestinataireUpdate,
)
from app.modules.destinataires.service import DestinataireService

router = APIRouter(prefix="/destinataires", tags=["Destinataires"])

CLIENT_OR_ADMIN_ROLES = (
    RoleUtilisateur.GESTIONNAIRE,
    RoleUtilisateur.CLIENT_EXPEDITEUR,
)


def get_destinataire_service(db: Session = Depends(get_db)) -> DestinataireService:
    return DestinataireService(db)


@router.get(
    "",
    response_model=PagedResponse[DestinataireRead],
    summary="Lister les destinataires (paginé et triable)",
    responses={
        400: {"description": "Champ de tri invalide"},
        401: {"description": "Authentification requise"},
        403: {"description": "Accès refusé"},
    },
)
def list_destinataires(
    search: str | None = Query(
        default=None,
        max_length=100,
        description="Rechercher par nom, prénom, email, téléphone ou adresse",
    ),
    params: PageParams = Depends(get_page_params),
    _: Utilisateur = Depends(require_roles(*CLIENT_OR_ADMIN_ROLES)),
    service: DestinataireService = Depends(get_destinataire_service),
) -> PagedResponse[DestinataireRead]:
    items, total = service.list_destinataires(params, search=search)
    return PagedResponse[DestinataireRead].create(
        items=to_read_list(items),
        total=total,
        params=params,
    )


@router.get(
    "/{destinataire_id}",
    response_model=DestinataireRead,
    summary="Récupérer un destinataire par son ID",
    responses={
        401: {"description": "Authentification requise"},
        403: {"description": "Accès refusé"},
        404: {"description": "Destinataire introuvable"},
    },
)
def get_destinataire(
    destinataire_id: int = Path(..., ge=1, description="Identifiant du destinataire"),
    _: Utilisateur = Depends(require_roles(*CLIENT_OR_ADMIN_ROLES)),
    service: DestinataireService = Depends(get_destinataire_service),
) -> DestinataireRead:
    destinataire = service.get_destinataire(destinataire_id)
    return to_read(destinataire)


@router.post(
    "",
    response_model=DestinataireRead,
    status_code=status.HTTP_201_CREATED,
    summary="Créer un nouveau destinataire",
    responses={
        401: {"description": "Authentification requise"},
        403: {"description": "Accès refusé"},
        409: {"description": "Email déjà utilisé"},
    },
)
def create_destinataire(
    payload: DestinataireCreate,
    _: Utilisateur = Depends(require_roles(*CLIENT_OR_ADMIN_ROLES)),
    service: DestinataireService = Depends(get_destinataire_service),
) -> DestinataireRead:
    destinataire = service.create_destinataire(payload)
    return to_read(destinataire)


@router.patch(
    "/{destinataire_id}",
    response_model=DestinataireRead,
    summary="Mettre à jour partiellement un destinataire",
    responses={
        400: {"description": "Champ non nullable fourni à null"},
        401: {"description": "Authentification requise"},
        403: {"description": "Réservé au rôle GESTIONNAIRE"},
        404: {"description": "Destinataire introuvable"},
        409: {"description": "Email déjà utilisé"},
    },
)
def update_destinataire(
    payload: DestinataireUpdate,
    destinataire_id: int = Path(..., ge=1, description="Identifiant du destinataire"),
    _: Utilisateur = Depends(require_roles(RoleUtilisateur.GESTIONNAIRE)),
    service: DestinataireService = Depends(get_destinataire_service),
) -> DestinataireRead:
    destinataire = service.update_destinataire(destinataire_id, payload)
    return to_read(destinataire)


@router.delete(
    "/{destinataire_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Supprimer un destinataire",
    responses={
        401: {"description": "Authentification requise"},
        403: {"description": "Réservé au rôle GESTIONNAIRE"},
        404: {"description": "Destinataire introuvable"},
        409: {
            "description": "Destinataire référencé par d'autres enregistrements",
        },
    },
)
def delete_destinataire(
    destinataire_id: int = Path(..., ge=1, description="Identifiant du destinataire"),
    _: Utilisateur = Depends(require_roles(RoleUtilisateur.GESTIONNAIRE)),
    service: DestinataireService = Depends(get_destinataire_service),
) -> None:
    service.delete_destinataire(destinataire_id)
