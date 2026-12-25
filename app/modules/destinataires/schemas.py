from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class DestinataireBase(BaseModel):
    """Champs communs d'un destinataire."""

    model_config = ConfigDict(str_strip_whitespace=True)

    nom: str = Field(..., min_length=1, max_length=100)
    prenom: str = Field(..., min_length=1, max_length=100)
    email: EmailStr = Field(..., max_length=255)
    telephone: str = Field(..., min_length=1, max_length=30)
    adresse: str = Field(..., min_length=1, max_length=255)


class DestinataireCreate(DestinataireBase):
    """Schéma d'entrée pour la création d'un destinataire."""

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return value.lower()


class DestinataireUpdate(BaseModel):
    """Schéma d'entrée pour la mise à jour partielle d'un destinataire."""

    model_config = ConfigDict(str_strip_whitespace=True)

    nom: str | None = Field(default=None, min_length=1, max_length=100)
    prenom: str | None = Field(default=None, min_length=1, max_length=100)
    email: EmailStr | None = Field(default=None, max_length=255)
    telephone: str | None = Field(default=None, min_length=1, max_length=30)
    adresse: str | None = Field(default=None, min_length=1, max_length=255)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.lower()


class DestinataireRead(DestinataireBase):
    """Schéma de sortie représentant un destinataire."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime
