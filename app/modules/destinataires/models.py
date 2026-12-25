from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy.orm import Mapped, relationship

from app.core.database import Base
from app.core.mixins import UserMixin

if TYPE_CHECKING:
    from app.modules.colis.models import Colis


class Destinataire(UserMixin, Base):
    """Destinataire d'un colis."""

    __tablename__ = "destinataires"

    colis: Mapped[list[Colis]] = relationship(
        back_populates="destinataire",
        passive_deletes="all",
    )
