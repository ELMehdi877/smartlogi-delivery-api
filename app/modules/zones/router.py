from fastapi import APIRouter, Depends, Path, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.pagination import PagedResponse, PageParams, get_page_params
from app.modules.zones.mapper import to_read, to_read_list
from app.modules.zones.schemas import ZoneCreate, ZoneRead, ZoneUpdate
from app.modules.zones.service import ZoneService

router = APIRouter(prefix="/zones", tags=["Zones"])


def get_zone_service(db: Session = Depends(get_db)) -> ZoneService:
    return ZoneService(db)


@router.get(
    "",
    response_model=PagedResponse[ZoneRead],
    summary="Lister les zones (paginé et triable)",
    responses={400: {"description": "Champ de tri invalide"}},
)
def list_zones(
    search: str | None = Query(
        default=None,
        max_length=100,
        description="Rechercher par nom ou code postal",
    ),
    params: PageParams = Depends(get_page_params),
    service: ZoneService = Depends(get_zone_service),
) -> PagedResponse[ZoneRead]:
    items, total = service.list_zones(params, search=search)
    return PagedResponse[ZoneRead].create(
        items=to_read_list(items),
        total=total,
        params=params,
    )


@router.get(
    "/{zone_id}",
    response_model=ZoneRead,
    summary="Récupérer une zone par son ID",
    responses={404: {"description": "Zone introuvable"}},
)
def get_zone(
    zone_id: int = Path(..., ge=1, description="Identifiant de la zone"),
    service: ZoneService = Depends(get_zone_service),
) -> ZoneRead:
    zone = service.get_zone(zone_id)
    return to_read(zone)


@router.post(
    "",
    response_model=ZoneRead,
    status_code=status.HTTP_201_CREATED,
    summary="Créer une nouvelle zone",
    responses={
        409: {"description": "Une zone portant ce nom existe déjà"},
    },
)
def create_zone(
    payload: ZoneCreate,
    service: ZoneService = Depends(get_zone_service),
) -> ZoneRead:
    zone = service.create_zone(payload)
    return to_read(zone)


@router.patch(
    "/{zone_id}",
    response_model=ZoneRead,
    summary="Mettre à jour partiellement une zone",
    responses={
        400: {"description": "Champ non nullable fourni à null"},
        404: {"description": "Zone introuvable"},
        409: {"description": "Une zone portant ce nom existe déjà"},
    },
)
def update_zone(
    payload: ZoneUpdate,
    zone_id: int = Path(..., ge=1, description="Identifiant de la zone"),
    service: ZoneService = Depends(get_zone_service),
) -> ZoneRead:
    zone = service.update_zone(zone_id, payload)
    return to_read(zone)


@router.delete(
    "/{zone_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Supprimer une zone",
    responses={
        404: {"description": "Zone introuvable"},
        409: {"description": "Zone référencée par des colis"},
    },
)
def delete_zone(
    zone_id: int = Path(..., ge=1, description="Identifiant de la zone"),
    service: ZoneService = Depends(get_zone_service),
) -> None:
    service.delete_zone(zone_id)
