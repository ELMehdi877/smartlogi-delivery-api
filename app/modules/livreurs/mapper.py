from collections.abc import Sequence

from app.modules.livreurs.models import Livreur
from app.modules.livreurs.schemas import LivreurCreate, LivreurRead


def to_entity(payload: LivreurCreate) -> Livreur:
    """Convertit un sch?ma LivreurCreate en mod?le Livreur."""
    return Livreur(
        nom=payload.nom,
        prenom=payload.prenom,
        email=payload.email,
        telephone=payload.telephone,
        adresse=payload.adresse,
        vehicule=payload.vehicule,
        zone_id=payload.zone_id,
    )


def to_read(livreur: Livreur) -> LivreurRead:
    """Convertit un mod?le Livreur en sch?ma LivreurRead."""
    return LivreurRead(
        id=livreur.id,
        nom=livreur.nom,
        prenom=livreur.prenom,
        email=livreur.email,
        telephone=livreur.telephone,
        adresse=livreur.adresse,
        vehicule=livreur.vehicule,
        zone_id=livreur.zone_id,
        created_at=livreur.created_at,
        updated_at=livreur.updated_at,
    )


def to_read_list(livreurs: Sequence[Livreur]) -> list[LivreurRead]:
    """Convertit une s?quence de Livreur en liste de LivreurRead."""
    return [to_read(livreur) for livreur in livreurs]
