from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.colis.models import StatutColis


class ColisCommonFields(BaseModel):
    """Champs métier partagés d'un colis."""

    model_config = ConfigDict(str_strip_whitespace=True)

    description: str = Field(..., min_length=1)
    poids: float = Field(..., gt=0, allow_inf_nan=False)
    priorite: str = Field(..., min_length=1, max_length=50)
    ville_destination: str = Field(..., min_length=1, max_length=100)
    chemin_preuve_livraison: str | None = Field(
        default=None,
        min_length=1,
        max_length=255,
    )
    destinataire_id: int = Field(..., ge=1)
    zone_id: int = Field(..., ge=1)
    livreur_id: int | None = Field(default=None, ge=1)


class ColisCreate(ColisCommonFields):
    """Schéma d'entrée pour la création d'un colis (statut initial : CREE)."""

    client_id: int | None = Field(default=None, ge=1)


class ColisUpdate(BaseModel):
    """Schéma d'entrée pour la mise à jour partielle d'un colis (hors statut)."""

    model_config = ConfigDict(str_strip_whitespace=True)

    description: str | None = Field(default=None, min_length=1)
    poids: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    priorite: str | None = Field(default=None, min_length=1, max_length=50)
    ville_destination: str | None = Field(default=None, min_length=1, max_length=100)
    chemin_preuve_livraison: str | None = Field(
        default=None,
        min_length=1,
        max_length=255,
    )
    client_id: int | None = Field(default=None, ge=1)
    destinataire_id: int | None = Field(default=None, ge=1)
    zone_id: int | None = Field(default=None, ge=1)
    livreur_id: int | None = Field(default=None, ge=1)


class ColisStatutUpdate(BaseModel):
    """Schéma d'entrée pour faire évoluer le statut d'un colis."""

    model_config = ConfigDict(str_strip_whitespace=True)

    statut: StatutColis
    commentaire: str | None = Field(default=None, max_length=2000)

    @field_validator("commentaire")
    @classmethod
    def normalize_commentaire(cls, value: str | None) -> str | None:
        if value == "":
            return None
        return value


class ColisRead(ColisCommonFields):
    """Schéma de sortie représentant un colis."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    client_id: int
    statut: StatutColis
    created_at: datetime
    updated_at: datetime


class ColisAssignRequest(BaseModel):
    """Schéma d'entrée pour l'affectation d'un livreur à un colis."""

    livreur_id: int = Field(..., ge=1)


class ColisSuiviEtape(BaseModel):
    """Étape chronologique exposée dans la vue de suivi destinataire."""

    model_config = ConfigDict(from_attributes=True)

    statut_colis: str
    date_changement: datetime
    commentaire: str | None


class ColisSuiviRead(BaseModel):
    """Vue épurée de suivi d'un colis destinée au destinataire."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    statut: StatutColis
    priorite: str
    ville_destination: str
    zone_nom: str
    zone_code_postal: str
    created_at: datetime
    updated_at: datetime
    historique: list[ColisSuiviEtape]


class ColisPublicStatutRead(BaseModel):
    """Vue publique minimale du statut d'un colis (aucune donnée sensible)."""

    model_config = ConfigDict(from_attributes=True)

    statut: StatutColis
    updated_at: datetime
    ville_destination: str
