from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, Enum, ForeignKey, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.mixins import TimestampMixin

if TYPE_CHECKING:
    from app.modules.clients.models import ClientExpediteur
    from app.modules.livreurs.models import Livreur


class RoleUtilisateur(StrEnum):
    """Rôles RBAC définis pour les utilisateurs de SmartLogi."""

    GESTIONNAIRE = "GESTIONNAIRE"
    LIVREUR = "LIVREUR"
    CLIENT_EXPEDITEUR = "CLIENT_EXPEDITEUR"


class Utilisateur(TimestampMixin, Base):
    """Compte d'authentification rattaché optionnellement à un profil métier."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "client_id IS NULL OR livreur_id IS NULL",
            name="profil_exclusif",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        unique=True,
        index=True,
    )
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[RoleUtilisateur] = mapped_column(
        Enum(
            RoleUtilisateur,
            name="role_utilisateur_enum",
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        nullable=False,
        index=True,
    )
    actif: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )

    client_id: Mapped[int | None] = mapped_column(
        ForeignKey("clients.id", ondelete="CASCADE"),
        nullable=True,
        unique=True,
    )
    livreur_id: Mapped[int | None] = mapped_column(
        ForeignKey("livreurs.id", ondelete="CASCADE"),
        nullable=True,
        unique=True,
    )

    client: Mapped[ClientExpediteur | None] = relationship()
    livreur: Mapped[Livreur | None] = relationship()
