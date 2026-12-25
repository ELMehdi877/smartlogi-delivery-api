from datetime import datetime

from pydantic import BaseModel, ConfigDict


class HistoriqueRead(BaseModel):
    """Schéma de sortie représentant une entrée d'historique de livraison."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    colis_id: int
    statut_colis: str
    date_changement: datetime
    commentaire: str | None
