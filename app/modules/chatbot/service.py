import logging

import httpx
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.core.config import settings
from app.core.exceptions import ExternalServiceError
from app.modules.chatbot.schemas import ChatRequest, ChatResponse
from app.modules.colis.models import StatutColis
from app.modules.colis.service import ColisService

logger = logging.getLogger("app.modules.chatbot")

STATUT_DESCRIPTIONS: dict[StatutColis, str] = {
    StatutColis.CREE: "Le colis a été enregistré et attend d'être collecté.",
    StatutColis.COLLECTE: "Le colis a été ramassé auprès de l'expéditeur.",
    StatutColis.EN_STOCK: "Le colis se trouve au dépôt / hub logistique.",
    StatutColis.EN_TRANSIT: "Le colis est en cours d'acheminement vers le destinataire.",
    StatutColis.LIVRE: "Le colis a été livré au destinataire (statut final).",
}


class ChatbotService:
    """Orchestration métier et appel HTTP asynchrone vers le modèle IA."""

    def __init__(
        self,
        db: Session,
        *,
        api_url: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
        timeout_seconds: float | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.db = db
        self.colis_service = ColisService(db)
        self.api_url = (
            settings.CHATBOT_API_URL if api_url is None else api_url
        )
        self.api_key = (
            settings.CHATBOT_API_KEY if api_key is None else api_key
        )
        self.model = settings.CHATBOT_MODEL if model is None else model
        self.timeout_seconds = (
            settings.CHATBOT_TIMEOUT_SECONDS
            if timeout_seconds is None
            else timeout_seconds
        )
        self.transport = transport

    def _build_system_prompt(
        self,
        colis_id: int | None,
    ) -> tuple[str, StatutColis | None]:
        lines = [
            "Tu es l'assistant officiel de SmartLogi Delivery API.",
            "Réponds en français, de façon claire, concise et factuelle.",
            "N'invente aucune information de suivi absente du contexte fourni.",
            "",
            "Cycle de vie linéaire d'un colis SmartLogi :",
            "CREE -> COLLECTE -> EN_STOCK -> EN_TRANSIT -> LIVRE",
            "",
            "Signification des statuts :",
        ]
        for statut, description in STATUT_DESCRIPTIONS.items():
            lines.append(f"- {statut.value} : {description}")

        if colis_id is None:
            return "\n".join(lines), None

        colis, zone, historiques = self.colis_service.get_suivi(colis_id)
        lines.extend(
            [
                "",
                "Données du colis demandé (sans données personnelles) :",
                f"- ID : {colis.id}",
                f"- Statut actuel : {colis.statut.value}",
                f"- Priorité : {colis.priorite}",
                f"- Ville de destination : {colis.ville_destination}",
                f"- Zone : {zone.nom} ({zone.code_postal})",
                f"- Créé le : {colis.created_at.isoformat()}",
                f"- Mis à jour le : {colis.updated_at.isoformat()}",
                "- Historique chronologique :",
            ]
        )
        if not historiques:
            lines.append("  (aucune entrée)")
        else:
            for entry in historiques:
                comment = entry.commentaire or "sans commentaire"
                lines.append(
                    f"  * {entry.date_changement.isoformat()} | {entry.statut_colis} | {comment}"
                )
        return "\n".join(lines), colis.statut

    async def ask(self, payload: ChatRequest) -> ChatResponse:
        api_url = (self.api_url or "").strip()
        if not api_url:
            raise ExternalServiceError(
                "Le service chatbot n'est pas configuré (CHATBOT_API_URL manquant)"
            )

        model_name = (self.model or "").strip()
        if not model_name:
            raise ExternalServiceError(
                "Le modèle chatbot n'est pas configuré (CHATBOT_MODEL manquant)"
            )

        system_prompt, statut_colis = await run_in_threadpool(
            self._build_system_prompt,
            payload.colis_id,
        )

        headers = {"Content-Type": "application/json"}
        api_key = (self.api_key or "").strip()
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"

        request_body = {
            "model": model_name,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": payload.message},
            ],
            "stream": False,
        }

        timeout = httpx.Timeout(
            self.timeout_seconds,
            connect=min(10.0, self.timeout_seconds),
        )

        try:
            async with httpx.AsyncClient(
                timeout=timeout,
                transport=self.transport,
            ) as http_client:
                response = await http_client.post(
                    api_url,
                    headers=headers,
                    json=request_body,
                )
                response.raise_for_status()
        except httpx.TimeoutException as exc:
            logger.error("Timeout lors de l'appel au chatbot (%s)", api_url)
            raise ExternalServiceError(
                "Délai d'attente dépassé lors de l'appel au service chatbot"
            ) from exc
        except httpx.HTTPStatusError as exc:
            logger.error(
                "Erreur HTTP %s retournée par le chatbot",
                exc.response.status_code,
            )
            raise ExternalServiceError(
                f"Le service chatbot a retourné une erreur HTTP {exc.response.status_code}"
            ) from exc
        except httpx.RequestError as exc:
            logger.error("Erreur réseau lors de l'appel au chatbot : %s", exc)
            raise ExternalServiceError(
                "Impossible de joindre le service chatbot"
            ) from exc

        try:
            data = response.json()
        except ValueError as exc:
            logger.error("Réponse non JSON reçue du chatbot")
            raise ExternalServiceError(
                "Réponse invalide reçue du service chatbot"
            ) from exc

        choices = data.get("choices") if isinstance(data, dict) else None
        first = choices[0] if isinstance(choices, list) and choices else None
        message = first.get("message") if isinstance(first, dict) else None
        content = message.get("content") if isinstance(message, dict) else None

        if not isinstance(content, str) or not content.strip():
            logger.error("Structure de réponse chatbot inattendue")
            raise ExternalServiceError(
                "Réponse invalide reçue du service chatbot"
            )

        used_model = data.get("model") if isinstance(data.get("model"), str) else model_name
        logger.info(
            "Réponse chatbot générée: model=%s colis_id=%s",
            used_model,
            payload.colis_id,
        )
        return ChatResponse(
            reply=content.strip(),
            colis_id=payload.colis_id,
            statut_colis=statut_colis,
            model=used_model,
        )
