"""Registre central des modèles SQLAlchemy (mappers et metadata)."""

from app.modules.auth.models import RoleUtilisateur, Utilisateur
from app.modules.clients.models import ClientExpediteur
from app.modules.colis.models import Colis
from app.modules.destinataires.models import Destinataire
from app.modules.historique.models import HistoriqueLivraison
from app.modules.livreurs.models import Livreur
from app.modules.zones.models import Zone

__all__ = [
    "ClientExpediteur",
    "Colis",
    "Destinataire",
    "HistoriqueLivraison",
    "Livreur",
    "RoleUtilisateur",
    "Utilisateur",
    "Zone",
]
