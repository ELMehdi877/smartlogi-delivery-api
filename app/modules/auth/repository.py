from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.auth.models import RoleUtilisateur, Utilisateur


class UtilisateurRepository:
    """Accès aux données PostgreSQL pour l'entité Utilisateur."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, user_id: int) -> Utilisateur | None:
        return self.db.get(Utilisateur, user_id)

    def get_by_email(self, email: str) -> Utilisateur | None:
        stmt = select(Utilisateur).where(
            func.lower(Utilisateur.email) == email.lower()
        )
        return self.db.scalar(stmt)

    def exists_by_role(self, role: RoleUtilisateur) -> bool:
        stmt = select(Utilisateur.id).where(Utilisateur.role == role).limit(1)
        return self.db.scalar(stmt) is not None

    def create(self, user: Utilisateur) -> Utilisateur:
        self.db.add(user)
        self.db.flush()
        self.db.refresh(user)
        return user
