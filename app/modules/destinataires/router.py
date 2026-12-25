from fastapi import APIRouter, Depends, Path, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.pagination import PagedResponse, PageParams, get_page_params
from app.modules.destinataires.schemas import (
    DestinataireCreate,
    DestinataireRead,
    DestinataireUpdate,
)
from app.modules.destinataires.service import DestinataireService

router = APIRouter(prefix="/destinataires", tags=["Destinataires"])


def get_destinataire_service(db: Session = Depends(get_db)) -> DestinataireService:
    return DestinataireService(db)


@router.get(
    "",
    response_model=PagedResponse[DestinataireRead],
    summary="Lister les destinataires (paginé et triable)",
)
def list_destinataires(
    params: PageParams = Depends(get_page_params),
    service: DestinataireService = Depends(get_destinataire_service),
) -> PagedResponse[DestinataireRead]:
    items, total = service.list_destinataires(params)
    return PagedResponse[DestinataireRead].create(
        items=[DestinataireRead.model_validate(dest) for dest in items],
        total=total,
        params=params,
    )


@router.get(
    "/{destinataire_id}",
    response_model=DestinataireRead,
    summary="Récupérer un destinataire par son ID",
)
def get_destinataire(
    destinataire_id: int = Path(..., ge=1, description="Identifiant du destinataire"),
    service: DestinataireService = Depends(get_destinataire_service),
) -> DestinataireRead:
    destinataire = service.get_destinataire(destinataire_id)
    return DestinataireRead.model_validate(destinataire)


@router.post(
    "",
    response_model=DestinataireRead,
    status_code=status.HTTP_201_CREATED,
    summary="Créer un nouveau destinataire",
)
def create_destinataire(
    payload: DestinataireCreate,
    service: DestinataireService = Depends(get_destinataire_service),
) -> DestinataireRead:
    destinataire = service.create_destinataire(payload)
    return DestinataireRead.model_validate(destinataire)


@router.patch(
    "/{destinataire_id}",
    response_model=DestinataireRead,
    summary="Mettre à jour partiellement un destinataire",
)
def update_destinataire(
    payload: DestinataireUpdate,
    destinataire_id: int = Path(..., ge=1, description="Identifiant du destinataire"),
    service: DestinataireService = Depends(get_destinataire_service),
) -> DestinataireRead:
    destinataire = service.update_destinataire(destinataire_id, payload)
    return DestinataireRead.model_validate(destinataire)


@router.delete(
    "/{destinataire_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Supprimer un destinataire",
)
def delete_destinataire(
    destinataire_id: int = Path(..., ge=1, description="Identifiant du destinataire"),
    service: DestinataireService = Depends(get_destinataire_service),
) -> None:
    service.delete_destinataire(destinataire_id)