from collections.abc import Sequence

from app.modules.colis.models import Colis, StatutColis
from app.modules.colis.schemas import (
    ColisCreate,
    ColisRead,
    ColisSuiviEtape,
    ColisSuiviRead,
)
from app.modules.historique.models import HistoriqueLivraison
from app.modules.zones.models import Zone


def to_entity(
    payload: ColisCreate,
    statut: StatutColis = StatutColis.CREE,
) -> Colis:
    """Convertit un sch?ma ColisCreate en mod?le Colis."""
    return Colis(
        description=payload.description,
        poids=payload.poids,
        statut=statut,
        priorite=payload.priorite,
        ville_destination=payload.ville_destination,
        chemin_preuve_livraison=payload.chemin_preuve_livraison,
        client_id=payload.client_id,
        destinataire_id=payload.destinataire_id,
        zone_id=payload.zone_id,
        livreur_id=payload.livreur_id,
    )


def to_read(colis: Colis) -> ColisRead:
    """Convertit un mod?le Colis en sch?ma ColisRead."""
    return ColisRead(
        id=colis.id,
        description=colis.description,
        poids=colis.poids,
        statut=colis.statut,
        priorite=colis.priorite,
        ville_destination=colis.ville_destination,
        chemin_preuve_livraison=colis.chemin_preuve_livraison,
        client_id=colis.client_id,
        destinataire_id=colis.destinataire_id,
        zone_id=colis.zone_id,
        livreur_id=colis.livreur_id,
        created_at=colis.created_at,
        updated_at=colis.updated_at,
    )


def to_read_list(colis_items: Sequence[Colis]) -> list[ColisRead]:
    """Convertit une s?quence de Colis en liste de ColisRead."""
    return [to_read(colis) for colis in colis_items]


def to_suivi_read(
    colis: Colis,
    zone: Zone,
    historiques: Sequence[HistoriqueLivraison],
) -> ColisSuiviRead:
    """Convertit un colis, sa zone et son historique en vue de suivi destinataire."""
    return ColisSuiviRead(
        id=colis.id,
        statut=colis.statut,
        priorite=colis.priorite,
        ville_destination=colis.ville_destination,
        zone_nom=zone.nom,
        zone_code_postal=zone.code_postal,
        created_at=colis.created_at,
        updated_at=colis.updated_at,
        historique=[
            ColisSuiviEtape(
                statut_colis=entry.statut_colis,
                date_changement=entry.date_changement,
                commentaire=entry.commentaire,
            )
            for entry in historiques
        ],
    )
