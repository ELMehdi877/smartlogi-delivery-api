from collections.abc import Sequence

from app.modules.historique.models import HistoriqueLivraison
from app.modules.historique.schemas import HistoriqueRead


def to_entity(
    colis_id: int,
    statut_colis: str,
    commentaire: str | None = None,
) -> HistoriqueLivraison:
    """Cr?e une entit? HistoriqueLivraison ? partir des donn?es m?tier."""
    return HistoriqueLivraison(
        colis_id=colis_id,
        statut_colis=statut_colis,
        commentaire=commentaire,
    )


def to_read(entry: HistoriqueLivraison) -> HistoriqueRead:
    """Convertit un mod?le HistoriqueLivraison en sch?ma HistoriqueRead."""
    return HistoriqueRead(
        id=entry.id,
        colis_id=entry.colis_id,
        statut_colis=entry.statut_colis,
        date_changement=entry.date_changement,
        commentaire=entry.commentaire,
    )


def to_read_list(entries: Sequence[HistoriqueLivraison]) -> list[HistoriqueRead]:
    """Convertit une s?quence de HistoriqueLivraison en liste de HistoriqueRead."""
    return [to_read(entry) for entry in entries]
