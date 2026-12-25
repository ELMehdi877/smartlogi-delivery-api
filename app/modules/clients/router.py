from fastapi import APIRouter, Depends, Path, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.pagination import PagedResponse, PageParams, get_page_params
from app.modules.clients.schemas import ClientCreate, ClientRead, ClientUpdate
from app.modules.clients.service import ClientService

router = APIRouter(prefix="/clients", tags=["Clients"])


def get_client_service(db: Session = Depends(get_db)) -> ClientService:
    return ClientService(db)


@router.get(
    "",
    response_model=PagedResponse[ClientRead],
    summary="Lister les clients expéditeurs (paginé et triable)",
)
def list_clients(
    params: PageParams = Depends(get_page_params),
    service: ClientService = Depends(get_client_service),
) -> PagedResponse[ClientRead]:
    items, total = service.list_clients(params)
    return PagedResponse[ClientRead].create(
        items=[ClientRead.model_validate(client) for client in items],
        total=total,
        params=params,
    )


@router.get(
    "/{client_id}",
    response_model=ClientRead,
    summary="Récupérer un client expéditeur par son ID",
)
def get_client(
    client_id: int = Path(..., ge=1, description="Identifiant du client"),
    service: ClientService = Depends(get_client_service),
) -> ClientRead:
    client = service.get_client(client_id)
    return ClientRead.model_validate(client)


@router.post(
    "",
    response_model=ClientRead,
    status_code=status.HTTP_201_CREATED,
    summary="Créer un nouveau client expéditeur",
)
def create_client(
    payload: ClientCreate,
    service: ClientService = Depends(get_client_service),
) -> ClientRead:
    client = service.create_client(payload)
    return ClientRead.model_validate(client)


@router.patch(
    "/{client_id}",
    response_model=ClientRead,
    summary="Mettre à jour partiellement un client expéditeur",
)
def update_client(
    payload: ClientUpdate,
    client_id: int = Path(..., ge=1, description="Identifiant du client"),
    service: ClientService = Depends(get_client_service),
) -> ClientRead:
    client = service.update_client(client_id, payload)
    return ClientRead.model_validate(client)


@router.delete(
    "/{client_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Supprimer un client expéditeur",
)
def delete_client(
    client_id: int = Path(..., ge=1, description="Identifiant du client"),
    service: ClientService = Depends(get_client_service),
) -> None:
    service.delete_client(client_id)