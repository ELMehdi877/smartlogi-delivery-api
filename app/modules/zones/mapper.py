from collections.abc import Sequence

from app.modules.zones.models import Zone
from app.modules.zones.schemas import ZoneCreate, ZoneRead


def to_entity(payload: ZoneCreate) -> Zone:
    """Convertit un schéma ZoneCreate en modèle Zone."""
    return Zone(
        nom=payload.nom,
        code_postal=payload.code_postal,
    )


def to_read(zone: Zone) -> ZoneRead:
    """Convertit un modèle Zone en schéma ZoneRead."""
    return ZoneRead(
        id=zone.id,
        nom=zone.nom,
        code_postal=zone.code_postal,
        created_at=zone.created_at,
        updated_at=zone.updated_at,
    )


def to_read_list(zones: Sequence[Zone]) -> list[ZoneRead]:
    """Convertit une séquence de Zone en liste de ZoneRead."""
    return [to_read(zone) for zone in zones]
