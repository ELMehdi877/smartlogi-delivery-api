from fastapi import APIRouter, Depends, status

from app.modules.auth.dependencies import (
    get_auth_service,
    get_current_user,
    require_roles,
)
from app.modules.auth.mapper import to_read
from app.modules.auth.models import RoleUtilisateur, Utilisateur
from app.modules.auth.schemas import (
    LoginRequest,
    RegisterClientRequest,
    RegisterLivreurRequest,
    TokenResponse,
    UtilisateurRead,
)
from app.modules.auth.service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentification"])


@router.post(
    "/register",
    response_model=UtilisateurRead,
    status_code=status.HTTP_201_CREATED,
    summary="Inscrire un nouveau client expéditeur",
    responses={409: {"description": "Email déjà utilisé"}},
)
def register_client(
    payload: RegisterClientRequest,
    service: AuthService = Depends(get_auth_service),
) -> UtilisateurRead:
    user = service.register_client(payload)
    return to_read(user)


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="S'authentifier et obtenir un access token JWT",
    responses={401: {"description": "Identifiants invalides ou compte désactivé"}},
)
def login(
    payload: LoginRequest,
    service: AuthService = Depends(get_auth_service),
) -> TokenResponse:
    return service.authenticate(payload)


@router.get(
    "/me",
    response_model=UtilisateurRead,
    summary="Consulter le profil de l'utilisateur authentifié",
    responses={401: {"description": "Jeton absent, expiré ou invalide"}},
)
def read_current_user(
    current_user: Utilisateur = Depends(get_current_user),
) -> UtilisateurRead:
    return to_read(current_user)


@router.post(
    "/livreurs",
    response_model=UtilisateurRead,
    status_code=status.HTTP_201_CREATED,
    summary="Créer un livreur et son compte utilisateur (Gestionnaire)",
    responses={
        401: {"description": "Authentification requise"},
        403: {"description": "Réservé au rôle GESTIONNAIRE"},
        404: {"description": "Zone introuvable"},
        409: {"description": "Email déjà utilisé"},
    },
)
def register_livreur(
    payload: RegisterLivreurRequest,
    _: Utilisateur = Depends(require_roles(RoleUtilisateur.GESTIONNAIRE)),
    service: AuthService = Depends(get_auth_service),
) -> UtilisateurRead:
    user = service.register_livreur(payload)
    return to_read(user)
