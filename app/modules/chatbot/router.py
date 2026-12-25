from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.chatbot.schemas import ChatRequest, ChatResponse
from app.modules.chatbot.service import ChatbotService

router = APIRouter(prefix="/chatbot", tags=["Chatbot"])


def get_chatbot_service(db: Session = Depends(get_db)) -> ChatbotService:
    return ChatbotService(db)


@router.post(
    "/ask",
    response_model=ChatResponse,
    summary="Interroger l'assistant IA SmartLogi",
    responses={
        404: {"description": "Colis introuvable"},
        502: {"description": "Service chatbot indisponible ou réponse invalide"},
    },
)
async def ask_chatbot(
    payload: ChatRequest,
    service: ChatbotService = Depends(get_chatbot_service),
) -> ChatResponse:
    return await service.ask(payload)
