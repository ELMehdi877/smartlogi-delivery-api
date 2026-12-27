import logging
from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.core import models  # noqa: F401
from app.core.config import settings
from app.core.database import SessionLocal, get_db
from app.core.exceptions import register_exception_handlers
from app.core.logging import setup_logging
from app.modules.auth.router import router as auth_router
from app.modules.auth.service import AuthService
from app.modules.chatbot.router import router as chatbot_router
from app.modules.clients.router import router as clients_router
from app.modules.colis.router import public_router as colis_public_router
from app.modules.colis.router import router as colis_router
from app.modules.destinataires.router import router as destinataires_router
from app.modules.historique.router import router as historique_router
from app.modules.livreurs.router import router as livreurs_router
from app.modules.zones.router import router as zones_router

logger = logging.getLogger("app.main")


def _bootstrap_initial_admin() -> None:
    """Crée le premier compte GESTIONNAIRE si configuré dans l'environnement."""
    if not settings.FIRST_ADMIN_EMAIL or not settings.FIRST_ADMIN_PASSWORD:
        return
    try:
        with SessionLocal() as db:
            AuthService(db).ensure_initial_admin(
                settings.FIRST_ADMIN_EMAIL,
                settings.FIRST_ADMIN_PASSWORD,
            )
    except Exception:
        logger.warning("Bootstrap du gestionnaire initial ignoré (base indisponible)")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Gère le cycle de vie au démarrage et à l'arrêt de l'application."""
    setup_logging()
    logger.info("Démarrage de %s (%s)", settings.APP_NAME, settings.APP_ENV)
    if get_db not in app.dependency_overrides:
        _bootstrap_initial_admin()
    yield
    logger.info("Arrêt de %s", settings.APP_NAME)


OPENAPI_TAGS = [
    {
        "name": "Authentification",
        "description": "Inscription client, connexion JWT, profil courant et comptes livreurs.",
    },
    {
        "name": "Suivi Public",
        "description": "Consultation publique du statut d'un colis sans authentification.",
    },
    {
        "name": "Zones",
        "description": "Gestion des zones géographiques de livraison.",
    },
    {
        "name": "Livreurs",
        "description": "Gestion des livreurs et de leur zone de rattachement.",
    },
    {
        "name": "Clients",
        "description": "Gestion des clients expéditeurs.",
    },
    {
        "name": "Destinataires",
        "description": "Gestion des destinataires de colis.",
    },
    {
        "name": "Colis",
        "description": (
            "CRUD colis, assignation de livreur, transitions de statut "
            "et vue de suivi destinataire."
        ),
    },
    {
        "name": "Historique",
        "description": "Consultation de l'historique des changements de statut.",
    },
    {
        "name": "Chatbot",
        "description": "Assistant IA de suivi connecté à un LLM local.",
    },
    {
        "name": "Health",
        "description": "Vérification de disponibilité de l'API.",
    },
]

app = FastAPI(
    title=settings.APP_NAME,
    description=(
        "API REST de gestion de livraisons SmartLogi (SDMS) "
        "avec authentification JWT, RBAC, suivi de colis et assistant IA."
    ),
    version="1.0.0",
    debug=settings.DEBUG,
    openapi_tags=OPENAPI_TAGS,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def add_security_headers(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    """Ajoute les en-têtes HTTP de durcissement sur toutes les réponses."""
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return response


register_exception_handlers(app)
app.include_router(auth_router, prefix="/api/v1")
app.include_router(colis_public_router, prefix="/api/v1")
app.include_router(zones_router, prefix="/api/v1")
app.include_router(livreurs_router, prefix="/api/v1")
app.include_router(clients_router, prefix="/api/v1")
app.include_router(destinataires_router, prefix="/api/v1")
app.include_router(colis_router, prefix="/api/v1")
app.include_router(historique_router, prefix="/api/v1")
app.include_router(chatbot_router, prefix="/api/v1")


@app.get(
    "/health",
    tags=["Health"],
    summary="Vérifier l'état de santé de l'API",
)
def health_check() -> dict[str, str]:
    """Vérifie que l'API répond correctement."""
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "env": settings.APP_ENV,
    }
