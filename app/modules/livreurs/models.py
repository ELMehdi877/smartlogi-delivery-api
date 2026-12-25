from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.mixins import UserMixin

if TYPE_CHECKING:
    from app.modules.colis.models import Colis
    from app.modules.zones.models import Zone


class Livreur(UserMixin, Base):
    """Livreur rattaché optionnellement à une zone géographique."""

    __tablename__ = "livreurs"

    vehicule: Mapped[str] = mapped_column(String(100), nullable=False)
    zone_id: Mapped[int | None] = mapped_column(
        ForeignKey("zones.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    zone: Mapped[Zone | None] = relationship(back_populates="livreurs")
    colis: Mapped[list[Colis]] = relationship(back_populates="livreur")
