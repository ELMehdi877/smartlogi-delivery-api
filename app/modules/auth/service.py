import logging

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_pgcode
from app.core.exceptions import (
    ConflictError,
    EntityNotFoundError,
    UnauthorizedError,
)
from app.core.security import (
    create_access_token,
    hash_password,
    verify_password,
)
from app.modules.auth.mapper import (
    to_client_entity,
    to_livreur_entity,
    to_user_entity,
)
from app.modules.auth.models import RoleUtilisateur, Utilisateur
from app.modules.auth.repository import UtilisateurRepository
from app.modules.auth.schemas import (
    LoginRequest,
    RegisterClientRequest,
    RegisterLivreurRequest,
    TokenResponse,
)
from app.modules.clients.repository import ClientRepository
from app.modules.livreurs.repository import LivreurRepository
from app.modules.zones.repository import ZoneRepository

logger = logging.getLogger("app.modules.auth")


class AuthService:
    """Logique métier d'authentification, d'inscription et de comptes RBAC."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = UtilisateurRepository(db)
        self.client_repo = ClientRepository(db)
        self.livreur_repo = LivreurRepository(db)
        self.zone_repo = ZoneRepository(db)

    def register_client(self, payload: RegisterClientRequest) -> Utilisateur:
        """Inscrit un client expéditeur et son compte utilisateur associé."""
        if (
            self.repo.get_by_email(payload.email) is not None
            or self.client_repo.get_by_email(payload.email) is not None
        ):
            raise ConflictError(
                f"Un compte ou client avec l'email '{payload.email}' existe déjà"
            )

        hashed = hash_password(payload.password)
        try:
            client = self.client_repo.create(to_client_entity(payload))
            user = self.repo.create(
                to_user_entity(
                    email=payload.email,
                    hashed_password=hashed,
                    role=RoleUtilisateur.CLIENT_EXPEDITEUR,
                    client_id=client.id,
                )
            )
            self.db.commit()
            self.db.refresh(user)
            logger.info(
                "Utilisateur client inscrit: id=%s client_id=%s",
                user.id,
                client.id,
            )
            return user
        except IntegrityError as exc:
            self.db.rollback()
            if get_pgcode(exc) == "23505":
                raise ConflictError(
                    f"Un compte ou client avec l'email '{payload.email}' existe déjà"
                ) from exc
            raise

    def register_livreur(self, payload: RegisterLivreurRequest) -> Utilisateur:
        """Crée un profil Livreur et son compte utilisateur (réservé Gestionnaire)."""
        if (
            self.repo.get_by_email(payload.email) is not None
            or self.livreur_repo.get_by_email(payload.email) is not None
        ):
            raise ConflictError(
                f"Un compte ou livreur avec l'email '{payload.email}' existe déjà"
            )

        if payload.zone_id is not None and self.zone_repo.get_by_id(payload.zone_id) is None:
            raise EntityNotFoundError(f"Zone avec l'id {payload.zone_id} introuvable")

        hashed = hash_password(payload.password)
        try:
            livreur = self.livreur_repo.create(to_livreur_entity(payload))
            user = self.repo.create(
                to_user_entity(
                    email=payload.email,
                    hashed_password=hashed,
                    role=RoleUtilisateur.LIVREUR,
                    livreur_id=livreur.id,
                )
            )
            self.db.commit()
            self.db.refresh(user)
            logger.info(
                "Utilisateur livreur créé: id=%s livreur_id=%s zone_id=%s",
                user.id,
                livreur.id,
                livreur.zone_id,
            )
            return user
        except IntegrityError as exc:
            self.db.rollback()
            pgcode = get_pgcode(exc)
            if pgcode == "23505":
                raise ConflictError(
                    f"Un compte ou livreur avec l'email '{payload.email}' existe déjà"
                ) from exc
            if pgcode == "23503":
                raise EntityNotFoundError(
                    f"Zone avec l'id {payload.zone_id} introuvable"
                ) from exc
            raise

    def authenticate(self, payload: LoginRequest) -> TokenResponse:
        """Authentifie un utilisateur actif et émet un access token JWT."""
        user = self.repo.get_by_email(payload.email)
        if user is None or not verify_password(payload.password, user.hashed_password):
            raise UnauthorizedError("Email ou mot de passe incorrect")

        if not user.actif:
            raise UnauthorizedError("Ce compte utilisateur est désactivé")

        token = create_access_token(subject=user.id, role=user.role.value)
        logger.info("Connexion réussie: user_id=%s role=%s", user.id, user.role.value)
        return TokenResponse(
            access_token=token,
            token_type="bearer",
            expires_in=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        )

    def get_active_user_by_id(self, user_id: int) -> Utilisateur:
        """Récupère un utilisateur actif par ID ou lève UnauthorizedError (401)."""
        user = self.repo.get_by_id(user_id)
        if user is None or not user.actif:
            raise UnauthorizedError("Utilisateur introuvable ou compte désactivé")
        return user

    def ensure_initial_admin(self, email: str, password: str) -> Utilisateur | None:
        """Crée le premier compte GESTIONNAIRE s'il n'en existe encore aucun."""
        clean_email = email.strip().lower()
        if not clean_email or len(password) < 8:
            return None
        if self.repo.exists_by_role(RoleUtilisateur.GESTIONNAIRE):
            return None
        if self.repo.get_by_email(clean_email) is not None:
            return None

        hashed = hash_password(password)
        try:
            admin = self.repo.create(
                to_user_entity(
                    email=clean_email,
                    hashed_password=hashed,
                    role=RoleUtilisateur.GESTIONNAIRE,
                )
            )
            self.db.commit()
            self.db.refresh(admin)
            logger.info("Gestionnaire initial créé: id=%s", admin.id)
            return admin
        except IntegrityError:
            self.db.rollback()
            return None
