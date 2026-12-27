from collections.abc import Sequence

from app.modules.colis.models import Colis, StatutColis
from app.modules.colis.schemas import (
    ColisCreate,
    ColisPublicStatutRead,
    ColisRead,
    ColisSuiviEtape,
    ColisSuiviRead,
)
from app.modules.historique.models import HistoriqueLivraison
from app.modules.zones.models import Zone


def to_entity(
    payload: ColisCreate,
    statut: StatutColis = StatutColis.CREE,
    client_id: int | None = None,
) -> Colis:
    """Convertit un schéma ColisCreate en modèle Colis."""
    resolved_client_id = client_id if client_id is not None else payload.client_id
    if resolved_client_id is None:
        raise ValueError("client_id doit être défini pour construire une entité Colis")
    return Colis(
        description=payload.description,
        poids=payload.poids,
        statut=statut,
        priorite=payload.priorite,
        ville_destination=payload.ville_destination,
        chemin_preuve_livraison=payload.chemin_preuve_livraison,
        client_id=resolved_client_id,
        destinataire_id=payload.destinataire_id,
        zone_id=payload.zone_id,
        livreur_id=payload.livreur_id,
    )


def to_read(colis: Colis) -> ColisRead:
    """Convertit un modèle Colis en schéma ColisRead."""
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
    """Convertit une séquence de Colis en liste de ColisRead."""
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


def to_public_statut_read(colis: Colis) -> ColisPublicStatutRead:
    """Convertit un modèle Colis en vue publique minimale sans données sensibles."""
    return ColisPublicStatutRead(
        statut=colis.statut,
        updated_at=colis.updated_at,
        ville_destination=colis.ville_destination,
    )
