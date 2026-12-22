from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, Enum, Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.mixins import TimestampMixin

if TYPE_CHECKING:
    from app.modules.clients.models import ClientExpediteur
    from app.modules.destinataires.models import Destinataire
    from app.modules.historique.models import HistoriqueLivraison
    from app.modules.livreurs.models import Livreur
    from app.modules.zones.models import Zone


class StatutColis(StrEnum):
    """Valeurs provisoires : à vérifier avec ton cahier des charges avant Alembic."""

    CREE = "CREE"
    COLLECTE = "COLLECTE"
    EN_STOCK = "EN_STOCK"
    EN_TRANSIT = "EN_TRANSIT"
    LIVRE = "LIVRE"


class Colis(TimestampMixin, Base):
    """Colis suivi par SmartLogi."""

    __tablename__ = "colis"
    __table_args__ = (
        CheckConstraint("poids > 0", name="poids_positif"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    poids: Mapped[float] = mapped_column(Float, nullable=False)
    statut: Mapped[StatutColis] = mapped_column(
        Enum(
            StatutColis,
            name="statut_colis_enum",
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        nullable=False,
        default=StatutColis.CREE,
        server_default=StatutColis.CREE.value,
        index=True,
    )
    priorite: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    ville_destination: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    chemin_preuve_livraison: Mapped[str | None] = mapped_column(String(255), nullable=True)

    client_id: Mapped[int] = mapped_column(
        ForeignKey("clients.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    destinataire_id: Mapped[int] = mapped_column(
        ForeignKey("destinataires.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    zone_id: Mapped[int] = mapped_column(
        ForeignKey("zones.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    livreur_id: Mapped[int | None] = mapped_column(
        ForeignKey("livreurs.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    client: Mapped[ClientExpediteur] = relationship(back_populates="colis")
    destinataire: Mapped[Destinataire] = relationship(back_populates="colis")
    zone: Mapped[Zone] = relationship(back_populates="colis")
    livreur: Mapped[Livreur | None] = relationship(back_populates="colis")
    historiques: Mapped[list[HistoriqueLivraison]] = relationship(
        back_populates="colis",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="HistoriqueLivraison.date_changement",
    )