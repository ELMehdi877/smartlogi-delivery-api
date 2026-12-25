from collections.abc import Sequence

from app.modules.clients.models import ClientExpediteur
from app.modules.clients.schemas import ClientCreate, ClientRead


def to_entity(payload: ClientCreate) -> ClientExpediteur:
    """Convertit un sch?ma ClientCreate en mod?le ClientExpediteur."""
    return ClientExpediteur(
        nom=payload.nom,
        prenom=payload.prenom,
        email=payload.email,
        telephone=payload.telephone,
        adresse=payload.adresse,
    )


def to_read(client: ClientExpediteur) -> ClientRead:
    """Convertit un mod?le ClientExpediteur en sch?ma ClientRead."""
    return ClientRead(
        id=client.id,
        nom=client.nom,
        prenom=client.prenom,
        email=client.email,
        telephone=client.telephone,
        adresse=client.adresse,
        created_at=client.created_at,
        updated_at=client.updated_at,
    )


def to_read_list(clients: Sequence[ClientExpediteur]) -> list[ClientRead]:
    """Convertit une s?quence de ClientExpediteur en liste de ClientRead."""
    return [to_read(client) for client in clients]
