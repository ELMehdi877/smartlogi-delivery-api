from collections.abc import Sequence

from app.modules.destinataires.models import Destinataire
from app.modules.destinataires.schemas import DestinataireCreate, DestinataireRead


def to_entity(payload: DestinataireCreate) -> Destinataire:
    """Convertit un sch?ma DestinataireCreate en mod?le Destinataire."""
    return Destinataire(
        nom=payload.nom,
        prenom=payload.prenom,
        email=payload.email,
        telephone=payload.telephone,
        adresse=payload.adresse,
    )


def to_read(destinataire: Destinataire) -> DestinataireRead:
    """Convertit un mod?le Destinataire en sch?ma DestinataireRead."""
    return DestinataireRead(
        id=destinataire.id,
        nom=destinataire.nom,
        prenom=destinataire.prenom,
        email=destinataire.email,
        telephone=destinataire.telephone,
        adresse=destinataire.adresse,
        created_at=destinataire.created_at,
        updated_at=destinataire.updated_at,
    )


def to_read_list(destinataires: Sequence[Destinataire]) -> list[DestinataireRead]:
    """Convertit une s?quence de Destinataire en liste de DestinataireRead."""
    return [to_read(destinataire) for destinataire in destinataires]
