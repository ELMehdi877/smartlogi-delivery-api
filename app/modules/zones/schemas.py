from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ZoneBase(BaseModel):
    """Champs communs d'une zone géographique."""

    model_config = ConfigDict(str_strip_whitespace=True)

    nom: str = Field(..., min_length=1, max_length=100)
    code_postal: str = Field(..., min_length=1, max_length=20)


class ZoneCreate(ZoneBase):
    """Schéma d'entrée pour la création d'une zone."""


class ZoneUpdate(BaseModel):
    """Schéma d'entrée pour la mise à jour partielle d'une zone."""

    model_config = ConfigDict(str_strip_whitespace=True)

    nom: str | None = Field(default=None, min_length=1, max_length=100)
    code_postal: str | None = Field(default=None, min_length=1, max_length=20)


class ZoneRead(ZoneBase):
    """Schéma de sortie représentant une zone."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime
