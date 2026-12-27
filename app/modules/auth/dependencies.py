from collections.abc import Callable

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.security import decode_access_token
from app.modules.auth.models import RoleUtilisateur, Utilisateur
from app.modules.auth.service import AuthService

bearer_scheme = HTTPBearer(
    auto_error=False,
    scheme_name="BearerAuth",
    description="Access token JWT obtenu via POST /api/v1/auth/login.",
)


def get_auth_service(db: Session = Depends(get_db)) -> AuthService:
    """Fournit une instance d'AuthService injectée avec la session courante."""
    return AuthService(db)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    service: AuthService = Depends(get_auth_service),
) -> Utilisateur:
    """Extrait et valide le JWT Bearer, puis retourne l'utilisateur actif (ou 401)."""
    if (
        credentials is None
        or credentials.scheme.lower() != "bearer"
        or not credentials.credentials
    ):
        raise UnauthorizedError("Jeton Bearer manquant ou invalide")

    payload = decode_access_token(credentials.credentials)
    user_id = int(payload["sub"])
    user = service.get_active_user_by_id(user_id)
    if user.role.value != payload["role"]:
        raise UnauthorizedError("Rôle du jeton obsolète ou invalide")
    return user


def require_roles(
    *allowed_roles: RoleUtilisateur,
) -> Callable[[Utilisateur], Utilisateur]:
    """Fabrique une dépendance FastAPI vérifiant que le rôle figure parmi allowed_roles."""

    def role_checker(
        current_user: Utilisateur = Depends(get_current_user),
    ) -> Utilisateur:
        if current_user.role not in allowed_roles:
            raise ForbiddenError(
                "Accès refusé : votre rôle ne permet pas d'effectuer cette opération"
            )
        return current_user

    return role_checker
