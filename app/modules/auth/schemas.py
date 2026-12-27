from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.modules.auth.models import RoleUtilisateur


def _strip_if_str(value: object) -> object:
    if isinstance(value, str):
        return value.strip()
    return value


class RegisterClientRequest(BaseModel):
    """Schéma d'entrée pour l'inscription d'un client expéditeur."""

    nom: str = Field(..., min_length=1, max_length=100)
    prenom: str = Field(..., min_length=1, max_length=100)
    email: EmailStr = Field(..., max_length=255)
    telephone: str = Field(..., min_length=1, max_length=30)
    adresse: str = Field(..., min_length=1, max_length=255)
    password: str = Field(..., min_length=8, max_length=128)

    @field_validator("nom", "prenom", "email", "telephone", "adresse", mode="before")
    @classmethod
    def strip_profile_fields(cls, value: object) -> object:
        return _strip_if_str(value)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.lower()


class RegisterLivreurRequest(BaseModel):
    """Schéma d'entrée pour la création d'un livreur avec compte utilisateur."""

    nom: str = Field(..., min_length=1, max_length=100)
    prenom: str = Field(..., min_length=1, max_length=100)
    email: EmailStr = Field(..., max_length=255)
    telephone: str = Field(..., min_length=1, max_length=30)
    adresse: str = Field(..., min_length=1, max_length=255)
    vehicule: str = Field(..., min_length=1, max_length=100)
    zone_id: int | None = Field(default=None, ge=1)
    password: str = Field(..., min_length=8, max_length=128)

    @field_validator(
        "nom",
        "prenom",
        "email",
        "telephone",
        "adresse",
        "vehicule",
        mode="before",
    )
    @classmethod
    def strip_profile_fields(cls, value: object) -> object:
        return _strip_if_str(value)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.lower()


class LoginRequest(BaseModel):
    """Identifiants de connexion pour l'obtention d'un JWT."""

    email: EmailStr = Field(..., max_length=255)
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email", mode="before")
    @classmethod
    def strip_email(cls, value: object) -> object:
        return _strip_if_str(value)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.lower()


class TokenResponse(BaseModel):
    """Jeton d'accès JWT retourné après authentification réussie."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int


class UtilisateurRead(BaseModel):
    """Schéma de sortie représentant un compte utilisateur (sans mot de passe)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    role: RoleUtilisateur
    actif: bool
    client_id: int | None
    livreur_id: int | None
    created_at: datetime
    updated_at: datetime
