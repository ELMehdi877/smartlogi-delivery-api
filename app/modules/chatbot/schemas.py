from pydantic import BaseModel, ConfigDict, Field

from app.modules.colis.models import StatutColis


class ChatRequest(BaseModel):
    """Schéma d'entrée pour interroger l'assistant SmartLogi."""

    model_config = ConfigDict(
        str_strip_whitespace=True,
        json_schema_extra={
            "examples": [
                {
                    "message": "Où en est mon colis et quelle est la prochaine étape ?",
                    "colis_id": 1,
                }
            ]
        },
    )

    message: str = Field(
        ...,
        min_length=1,
        max_length=2000,
        description="Question posée à l'assistant IA SmartLogi",
    )
    colis_id: int | None = Field(
        default=None,
        ge=1,
        description="Identifiant optionnel du colis à inclure dans le contexte",
    )


class ChatResponse(BaseModel):
    """Schéma de sortie renvoyé par l'assistant SmartLogi."""

    reply: str = Field(..., description="Réponse générée par le modèle IA")
    colis_id: int | None = Field(
        default=None,
        description="Identifiant du colis inclus dans le contexte, s'il a été fourni",
    )
    statut_colis: StatutColis | None = Field(
        default=None,
        description="Statut actuel du colis inclus dans le contexte",
    )
    model: str | None = Field(
        default=None,
        description="Identifiant du modèle ayant généré la réponse",
    )
