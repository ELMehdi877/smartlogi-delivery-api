from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from sqlalchemy.exc import IntegrityError

from app.core.exceptions import (
    BusinessRuleError,
    ConflictError,
    EntityNotFoundError,
    ForbiddenError,
)
from app.core.pagination import PageParams, SortOrder
from app.modules.auth.models import RoleUtilisateur, Utilisateur
from app.modules.colis.models import Colis, StatutColis
from app.modules.colis.schemas import (
    ColisAssignRequest,
    ColisCreate,
    ColisStatutUpdate,
    ColisUpdate,
)
from app.modules.colis.service import ColisService


def _pg_integrity_error(pgcode: str) -> IntegrityError:
    orig = SimpleNamespace(pgcode=pgcode)
    return IntegrityError("stmt", {}, orig)  # type: ignore[arg-type]


def _make_colis_service() -> tuple[ColisService, MagicMock]:
    db = MagicMock()
    service = ColisService(db)
    service.repo = MagicMock()
    service.repo.SORT_COLUMNS = {"id": "id", "created_at": "created_at"}
    service.client_repo = MagicMock()
    service.destinataire_repo = MagicMock()
    service.zone_repo = MagicMock()
    service.livreur_repo = MagicMock()
    service.historique_repo = MagicMock()
    return service, db


def _sample_colis(
    *,
    colis_id: int = 1,
    statut: StatutColis = StatutColis.CREE,
    client_id: int = 10,
    zone_id: int = 2,
    livreur_id: int | None = None,
) -> Colis:
    return Colis(
        id=colis_id,
        description="Colis électronique",
        poids=3.0,
        statut=statut,
        priorite="HAUTE",
        ville_destination="Casablanca",
        client_id=client_id,
        destinataire_id=20,
        zone_id=zone_id,
        livreur_id=livreur_id,
    )


def _make_user(
    role: RoleUtilisateur,
    *,
    client_id: int | None = None,
    livreur_id: int | None = None,
) -> Utilisateur:
    return Utilisateur(
        id=99,
        email="user@smartlogi.ma",
        hashed_password="h",
        role=role,
        actif=True,
        client_id=client_id,
        livreur_id=livreur_id,
    )


def test_create_colis_creates_initial_historique_and_commits() -> None:
    service, db = _make_colis_service()
    service.client_repo.get_by_id.return_value = SimpleNamespace(id=10)
    service.destinataire_repo.get_by_id.return_value = SimpleNamespace(id=20)
    service.zone_repo.get_by_id.return_value = SimpleNamespace(id=2)

    def fake_create(entity: Colis) -> Colis:
        entity.id = 42
        return entity

    service.repo.create.side_effect = fake_create

    created = service.create_colis(
        ColisCreate(
            description="Imprimante laser",
            poids=7.5,
            priorite="NORMALE",
            ville_destination="Rabat",
            client_id=10,
            destinataire_id=20,
            zone_id=2,
        )
    )

    assert created.id == 42
    assert created.statut == StatutColis.CREE
    service.historique_repo.create.assert_called_once()
    hist_arg = service.historique_repo.create.call_args[0][0]
    assert hist_arg.colis_id == 42
    assert hist_arg.statut_colis == "CREE"
    assert hist_arg.commentaire == "Colis créé"
    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(created)


def test_create_colis_enforces_client_ownership_and_required_client_id() -> None:
    service, _ = _make_colis_service()
    service.client_repo.get_by_id.return_value = SimpleNamespace(id=10)
    service.destinataire_repo.get_by_id.return_value = SimpleNamespace(id=20)
    service.zone_repo.get_by_id.return_value = SimpleNamespace(id=2)
    service.repo.create.side_effect = lambda c: setattr(c, "id", 1) or c

    admin = _make_user(RoleUtilisateur.GESTIONNAIRE)
    with pytest.raises(BusinessRuleError):
        service.create_colis(
            ColisCreate(
                description="Sans client_id",
                poids=1.0,
                priorite="BASSE",
                ville_destination="Fès",
                destinataire_id=20,
                zone_id=2,
            ),
            current_user=admin,
        )

    client_user = _make_user(RoleUtilisateur.CLIENT_EXPEDITEUR, client_id=10)
    with pytest.raises(ForbiddenError):
        service.create_colis(
            ColisCreate(
                description="Autre client",
                poids=1.0,
                priorite="BASSE",
                ville_destination="Fès",
                client_id=999,
                destinataire_id=20,
                zone_id=2,
            ),
            current_user=client_user,
        )

    with pytest.raises(ForbiddenError):
        service.create_colis(
            ColisCreate(
                description="Avec livreur forcé",
                poids=1.0,
                priorite="BASSE",
                ville_destination="Fès",
                destinataire_id=20,
                zone_id=2,
                livreur_id=5,
            ),
            current_user=client_user,
        )

    auto_colis = service.create_colis(
        ColisCreate(
            description="Auto rattaché",
            poids=1.5,
            priorite="NORMALE",
            ville_destination="Fès",
            destinataire_id=20,
            zone_id=2,
        ),
        current_user=client_user,
    )
    assert auto_colis.client_id == 10


def test_create_colis_missing_fk_and_integrity_errors() -> None:
    service, db = _make_colis_service()
    payload = ColisCreate(
        description="Test FK",
        poids=2.0,
        priorite="NORMALE",
        ville_destination="Rabat",
        client_id=10,
        destinataire_id=20,
        zone_id=2,
        livreur_id=5,
    )

    service.client_repo.get_by_id.return_value = None
    with pytest.raises(EntityNotFoundError):
        service.create_colis(payload)

    service.client_repo.get_by_id.return_value = SimpleNamespace(id=10)
    service.destinataire_repo.get_by_id.return_value = None
    with pytest.raises(EntityNotFoundError):
        service.create_colis(payload)

    service.destinataire_repo.get_by_id.return_value = SimpleNamespace(id=20)
    service.zone_repo.get_by_id.return_value = None
    with pytest.raises(EntityNotFoundError):
        service.create_colis(payload)

    service.zone_repo.get_by_id.return_value = SimpleNamespace(id=2)
    service.livreur_repo.get_by_id.return_value = None
    with pytest.raises(EntityNotFoundError):
        service.create_colis(payload)

    service.livreur_repo.get_by_id.return_value = SimpleNamespace(id=5)
    service.repo.create.side_effect = _pg_integrity_error("23503")
    with pytest.raises(EntityNotFoundError):
        service.create_colis(payload)

    service.repo.create.side_effect = _pg_integrity_error("23514")
    with pytest.raises(BusinessRuleError):
        service.create_colis(payload)
    assert db.rollback.call_count == 2


def test_change_statut_linear_progression_and_invalid_transitions() -> None:
    service, db = _make_colis_service()
    colis = _sample_colis(statut=StatutColis.CREE, livreur_id=7)
    service.repo.get_by_id.return_value = colis

    def fake_update(target: Colis, data: dict[str, object]) -> Colis:
        for k, v in data.items():
            setattr(target, k, v)
        return target

    service.repo.update.side_effect = fake_update

    livreur = _make_user(RoleUtilisateur.LIVREUR, livreur_id=7)
    other_livreur = _make_user(RoleUtilisateur.LIVREUR, livreur_id=88)

    with pytest.raises(ForbiddenError):
        service.change_statut(
            1,
            ColisStatutUpdate(statut=StatutColis.COLLECTE),
            current_user=other_livreur,
        )

    with pytest.raises(BusinessRuleError):
        service.change_statut(
            1,
            ColisStatutUpdate(statut=StatutColis.CREE),
            current_user=livreur,
        )

    with pytest.raises(BusinessRuleError):
        service.change_statut(
            1,
            ColisStatutUpdate(statut=StatutColis.LIVRE),
            current_user=livreur,
        )

    for next_statut in (
        StatutColis.COLLECTE,
        StatutColis.EN_STOCK,
        StatutColis.EN_TRANSIT,
        StatutColis.LIVRE,
    ):
        updated = service.change_statut(
            1,
            ColisStatutUpdate(statut=next_statut, commentaire=f"Vers {next_statut}"),
            current_user=livreur,
        )
        assert updated.statut == next_statut

    assert service.historique_repo.create.call_count == 4
    assert db.commit.call_count == 4

    with pytest.raises(BusinessRuleError):
        service.change_statut(
            1,
            ColisStatutUpdate(statut=StatutColis.EN_TRANSIT),
            current_user=livreur,
        )


def test_assign_livreur_validates_status_existence_and_zone_match() -> None:
    service, db = _make_colis_service()

    delivered = _sample_colis(statut=StatutColis.LIVRE, zone_id=2)
    service.repo.get_by_id.return_value = delivered
    with pytest.raises(BusinessRuleError):
        service.assign_livreur(1, ColisAssignRequest(livreur_id=5))

    colis = _sample_colis(statut=StatutColis.EN_STOCK, zone_id=2)
    service.repo.get_by_id.return_value = colis
    service.livreur_repo.get_by_id.return_value = None
    with pytest.raises(EntityNotFoundError):
        service.assign_livreur(1, ColisAssignRequest(livreur_id=5))

    service.livreur_repo.get_by_id.return_value = SimpleNamespace(id=5, zone_id=None)
    with pytest.raises(BusinessRuleError):
        service.assign_livreur(1, ColisAssignRequest(livreur_id=5))

    service.livreur_repo.get_by_id.return_value = SimpleNamespace(id=5, zone_id=9)
    with pytest.raises(BusinessRuleError):
        service.assign_livreur(1, ColisAssignRequest(livreur_id=5))

    service.livreur_repo.get_by_id.return_value = SimpleNamespace(id=5, zone_id=2)
    service.repo.update.side_effect = lambda c, d: setattr(c, "livreur_id", d["livreur_id"]) or c

    assigned = service.assign_livreur(1, ColisAssignRequest(livreur_id=5))
    assert assigned.livreur_id == 5
    db.commit.assert_called_once()


def test_get_suivi_list_update_and_delete_colis() -> None:
    service, db = _make_colis_service()
    colis = _sample_colis(client_id=10, livreur_id=7, zone_id=2)
    service.repo.get_by_id.return_value = colis
    service.zone_repo.get_by_id.return_value = SimpleNamespace(
        id=2,
        nom="Maarif",
        code_postal="20100",
    )
    service.historique_repo.list_all_by_colis.return_value = []

    client_owner = _make_user(RoleUtilisateur.CLIENT_EXPEDITEUR, client_id=10)
    client_other = _make_user(RoleUtilisateur.CLIENT_EXPEDITEUR, client_id=99)

    with pytest.raises(ForbiddenError):
        service.get_suivi(1, current_user=client_other)

    got_colis, got_zone, _ = service.get_suivi(1, current_user=client_owner)
    assert got_colis.id == 1
    assert got_zone.nom == "Maarif"

    params = PageParams(page=1, size=10, sort_by="id", order=SortOrder.ASC)
    service.repo.list_paginated.return_value = ([colis], 1)
    items, total = service.list_colis(params=params, current_user=client_owner)
    assert total == 1 and len(items) == 1
    assert service.repo.list_paginated.call_args.kwargs["client_id"] == 10

    with pytest.raises(ForbiddenError):
        service.list_colis(params=params, client_id=99, current_user=client_owner)

    livreur = _make_user(RoleUtilisateur.LIVREUR, livreur_id=7)
    service.list_colis(params=params, current_user=livreur)
    assert service.repo.list_paginated.call_args.kwargs["livreur_id"] == 7

    with pytest.raises(ForbiddenError):
        service.list_colis(params=params, livreur_id=88, current_user=livreur)

    bad_sort = PageParams(page=1, size=10, sort_by="unknown", order=SortOrder.ASC)
    with pytest.raises(BusinessRuleError):
        service.list_colis(params=bad_sort)

    with pytest.raises(BusinessRuleError):
        service.update_colis(1, ColisUpdate(description=None))

    assert service.update_colis(1, ColisUpdate()) is colis

    service.repo.update.side_effect = (
        lambda c, d: setattr(c, "ville_destination", d["ville_destination"]) or c
    )
    updated = service.update_colis(1, ColisUpdate(ville_destination="Agadir"))
    assert updated.ville_destination == "Agadir"

    service.delete_colis(1)
    service.repo.delete.assert_called_once_with(colis)

    service.repo.delete.side_effect = _pg_integrity_error("23503")
    with pytest.raises(ConflictError):
        service.delete_colis(1)
    db.rollback.assert_called_once()
