from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.modules.colis.models import Colis


class HistoriqueLivraison(Base):
    """Trace des changements de statut d'un colis."""

    __tablename__ = "historique_livraisons"

    id: Mapped[int] = mapped_column(primary_key=True)
    statut_colis: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    date_changement: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        index=True,
    )
    commentaire: Mapped[str | None] = mapped_column(Text, nullable=True)
    colis_id: Mapped[int] = mapped_column(
        ForeignKey("colis.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    colis: Mapped[Colis] = relationship(back_populates="historiques")
