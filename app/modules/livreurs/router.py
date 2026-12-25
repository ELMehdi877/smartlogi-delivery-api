from fastapi import APIRouter, Depends, Path, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.pagination import PagedResponse, PageParams, get_page_params
from app.modules.livreurs.mapper import to_read, to_read_list
from app.modules.livreurs.schemas import LivreurCreate, LivreurRead, LivreurUpdate
from app.modules.livreurs.service import LivreurService

router = APIRouter(prefix="/livreurs", tags=["Livreurs"])


def get_livreur_service(db: Session = Depends(get_db)) -> LivreurService:
    return LivreurService(db)


@router.get(
    "",
    response_model=PagedResponse[LivreurRead],
    summary="Lister les livreurs (paginé, triable et filtrable par zone)",
)
def list_livreurs(
    zone_id: int | None = Query(
        default=None,
        ge=1,
        description="Filtrer par identifiant de zone",
    ),
    search: str | None = Query(
        default=None,
        max_length=100,
        description="Rechercher par nom, prénom, email, téléphone, adresse ou véhicule",
    ),
    params: PageParams = Depends(get_page_params),
    service: LivreurService = Depends(get_livreur_service),
) -> PagedResponse[LivreurRead]:
    items, total = service.list_livreurs(params, zone_id=zone_id, search=search)
    return PagedResponse[LivreurRead].create(
        items=to_read_list(items),
        total=total,
        params=params,
    )


@router.get(
    "/{livreur_id}",
    response_model=LivreurRead,
    summary="Récupérer un livreur par son ID",
)
def get_livreur(
    livreur_id: int = Path(..., ge=1, description="Identifiant du livreur"),
    service: LivreurService = Depends(get_livreur_service),
) -> LivreurRead:
    livreur = service.get_livreur(livreur_id)
    return to_read(livreur)


@router.post(
    "",
    response_model=LivreurRead,
    status_code=status.HTTP_201_CREATED,
    summary="Créer un nouveau livreur",
)
def create_livreur(
    payload: LivreurCreate,
    service: LivreurService = Depends(get_livreur_service),
) -> LivreurRead:
    livreur = service.create_livreur(payload)
    return to_read(livreur)


@router.patch(
    "/{livreur_id}",
    response_model=LivreurRead,
    summary="Mettre à jour partiellement un livreur",
)
def update_livreur(
    payload: LivreurUpdate,
    livreur_id: int = Path(..., ge=1, description="Identifiant du livreur"),
    service: LivreurService = Depends(get_livreur_service),
) -> LivreurRead:
    livreur = service.update_livreur(livreur_id, payload)
    return to_read(livreur)


@router.delete(
    "/{livreur_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Supprimer un livreur",
)
def delete_livreur(
    livreur_id: int = Path(..., ge=1, description="Identifiant du livreur"),
    service: LivreurService = Depends(get_livreur_service),
) -> None:
    service.delete_livreur(livreur_id)