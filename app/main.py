import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import setup_logging
from app.modules.clients.models import ClientExpediteur  # noqa: F401
from app.modules.colis.models import Colis  # noqa: F401
from app.modules.destinataires.models import Destinataire  # noqa: F401
from app.modules.historique.models import HistoriqueLivraison  # noqa: F401
from app.modules.livreurs.models import Livreur  # noqa: F401
from app.modules.zones.models import Zone  # noqa: F401
from app.modules.zones.router import router as zones_router
from app.modules.livreurs.router import router as livreurs_router
from app.modules.clients.router import router as clients_router
from app.modules.destinataires.router import router as destinataires_router
from app.modules.colis.router import router as colis_router
from app.modules.historique.router import router as historique_router

logger = logging.getLogger("app.main")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Gère le cycle de vie au démarrage et à l'arrêt de l'application."""
    setup_logging()
    logger.info("Démarrage de %s (%s)", settings.APP_NAME, settings.APP_ENV)
    yield
    logger.info("Arrêt de %s", settings.APP_NAME)


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    debug=settings.DEBUG,
    lifespan=lifespan,
)

register_exception_handlers(app)
app.include_router(zones_router, prefix="/api/v1")
app.include_router(livreurs_router, prefix="/api/v1")
app.include_router(clients_router, prefix="/api/v1")
app.include_router(destinataires_router, prefix="/api/v1")
app.include_router(colis_router, prefix="/api/v1")
app.include_router(historique_router, prefix="/api/v1")

@app.get("/health", tags=["Health"])
def health_check() -> dict[str, str]:
    """Vérifie que l'API répond correctement."""
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "env": settings.APP_ENV,
    }