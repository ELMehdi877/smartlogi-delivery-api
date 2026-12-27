from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.pagination import PagedResponse, PageParams, get_page_params
from app.modules.auth.dependencies import require_roles
from app.modules.auth.models import RoleUtilisateur
from app.modules.historique.mapper import to_read, to_read_list
from app.modules.historique.schemas import HistoriqueRead
from app.modules.historique.service import HistoriqueService

router = APIRouter(
    prefix="/historique",
    tags=["Historique"],
    dependencies=[Depends(require_roles(RoleUtilisateur.GESTIONNAIRE))],
    responses={
        401: {"description": "Authentification requise"},
        403: {"description": "Réservé au rôle GESTIONNAIRE"},
    },
)


def get_historique_service(db: Session = Depends(get_db)) -> HistoriqueService:
    return HistoriqueService(db)


@router.get(
    "",
    response_model=PagedResponse[HistoriqueRead],
    summary="Lister l'historique des livraisons (paginé, triable et filtrable)",
    responses={400: {"description": "Champ de tri invalide"}},
)
def list_historiques(
    colis_id: int | None = Query(
        default=None,
        ge=1,
        description="Filtrer par identifiant de colis",
    ),
    statut_colis: str | None = Query(
        default=None,
        min_length=1,
        max_length=50,
        description="Filtrer par statut (insensible à la casse)",
    ),
    params: PageParams = Depends(get_page_params),
    service: HistoriqueService = Depends(get_historique_service),
) -> PagedResponse[HistoriqueRead]:
    items, total = service.list_historiques(
        params=params,
        colis_id=colis_id,
        statut_colis=statut_colis,
    )
    return PagedResponse[HistoriqueRead].create(
        items=to_read_list(items),
        total=total,
        params=params,
    )


@router.get(
    "/{historique_id}",
    response_model=HistoriqueRead,
    summary="Récupérer une entrée d'historique par son ID",
    responses={404: {"description": "Entrée d'historique introuvable"}},
)
def get_historique(
    historique_id: int = Path(..., ge=1, description="Identifiant de l'historique"),
    service: HistoriqueService = Depends(get_historique_service),
) -> HistoriqueRead:
    entry = service.get_historique(historique_id)
    return to_read(entry)
