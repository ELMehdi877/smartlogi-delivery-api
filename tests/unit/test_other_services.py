import asyncio
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import MagicMock

import httpx
import pytest
from sqlalchemy.exc import IntegrityError

from app.core.exceptions import (
    BusinessRuleError,
    ConflictError,
    EntityNotFoundError,
    ExternalServiceError,
    ForbiddenError,
)
from app.core.pagination import PageParams, SortOrder
from app.modules.auth.models import RoleUtilisateur, Utilisateur
from app.modules.chatbot.schemas import ChatRequest
from app.modules.chatbot.service import ChatbotService
from app.modules.clients.schemas import ClientCreate, ClientUpdate
from app.modules.clients.service import ClientService
from app.modules.colis.models import StatutColis
from app.modules.destinataires.schemas import DestinataireCreate, DestinataireUpdate
from app.modules.destinataires.service import DestinataireService
from app.modules.historique.service import HistoriqueService
from app.modules.livreurs.schemas import LivreurCreate, LivreurUpdate
from app.modules.livreurs.service import LivreurService
from app.modules.zones.schemas import ZoneCreate, ZoneUpdate
from app.modules.zones.service import ZoneService


def _pg_err(code: str) -> IntegrityError:
    return IntegrityError("stmt", {}, SimpleNamespace(pgcode=code))  # type: ignore[arg-type]


def test_zone_service_crud_and_errors() -> None:
    db = MagicMock()
    svc = ZoneService(db)
    svc.repo = MagicMock()
    svc.repo.SORT_COLUMNS = {"id": "id"}

    svc.repo.get_by_id.return_value = None
    with pytest.raises(EntityNotFoundError):
        svc.get_zone(1)

    with pytest.raises(BusinessRuleError):
        svc.list_zones(PageParams(page=1, size=10, sort_by="bad", order=SortOrder.ASC))

    svc.repo.list_paginated.return_value = ([], 0)
    assert svc.list_zones(PageParams(page=1, size=10)) == ([], 0)

    svc.repo.get_by_nom.return_value = SimpleNamespace(id=2)
    with pytest.raises(ConflictError):
        svc.create_zone(ZoneCreate(nom="Maarif", code_postal="20100"))

    svc.repo.get_by_nom.return_value = None
    svc.repo.create.side_effect = lambda z: setattr(z, "id", 1) or z
    created = svc.create_zone(ZoneCreate(nom="Maarif", code_postal="20100"))
    assert created.id == 1

    svc.repo.get_by_id.return_value = created
    with pytest.raises(BusinessRuleError):
        svc.update_zone(1, ZoneUpdate(nom=None))
    assert svc.update_zone(1, ZoneUpdate()) is created

    svc.repo.get_by_nom.return_value = SimpleNamespace(id=99)
    with pytest.raises(ConflictError):
        svc.update_zone(1, ZoneUpdate(nom="Autre"))

    svc.repo.get_by_nom.return_value = None
    svc.repo.update.side_effect = lambda z, d: setattr(z, "nom", d["nom"]) or z
    assert svc.update_zone(1, ZoneUpdate(nom="Anfa")).nom == "Anfa"

    svc.delete_zone(1)
    svc.repo.delete.side_effect = _pg_err("23503")
    with pytest.raises(ConflictError):
        svc.delete_zone(1)


def test_client_and_destinataire_services_crud_and_errors() -> None:
    for svc_cls, create_cls, update_cls in (
        (ClientService, ClientCreate, ClientUpdate),
        (DestinataireService, DestinataireCreate, DestinataireUpdate),
    ):
        db = MagicMock()
        svc = svc_cls(db)
        svc.repo = MagicMock()
        svc.repo.SORT_COLUMNS = {"id": "id"}

        getter = getattr(
            svc,
            "get_client" if svc_cls is ClientService else "get_destinataire",
        )
        lister = getattr(
            svc,
            "list_clients" if svc_cls is ClientService else "list_destinataires",
        )
        creator = getattr(
            svc,
            "create_client" if svc_cls is ClientService else "create_destinataire",
        )
        updater = getattr(
            svc,
            "update_client" if svc_cls is ClientService else "update_destinataire",
        )
        deleter = getattr(
            svc,
            "delete_client" if svc_cls is ClientService else "delete_destinataire",
        )

        svc.repo.get_by_id.return_value = None
        with pytest.raises(EntityNotFoundError):
            getter(1)

        with pytest.raises(BusinessRuleError):
            lister(PageParams(page=1, size=10, sort_by="bad"))
        svc.repo.list_paginated.return_value = ([], 0)
        assert lister(PageParams(page=1, size=10)) == ([], 0)

        payload = create_cls(
            nom="Test",
            prenom="User",
            email="u@smartlogi.ma",
            telephone="0600000000",
            adresse="Casa",
        )
        svc.repo.get_by_email.return_value = SimpleNamespace(id=2)
        with pytest.raises(ConflictError):
            creator(payload)

        svc.repo.get_by_email.return_value = None
        svc.repo.create.side_effect = lambda e: setattr(e, "id", 1) or e
        ent = creator(payload)
        assert ent.id == 1

        svc.repo.get_by_id.return_value = ent
        with pytest.raises(BusinessRuleError):
            updater(1, update_cls(nom=None))
        assert updater(1, update_cls()) is ent

        svc.repo.get_by_email.return_value = SimpleNamespace(id=99)
        with pytest.raises(ConflictError):
            updater(1, update_cls(email="taken@smartlogi.ma"))

        svc.repo.get_by_email.return_value = None
        svc.repo.update.side_effect = lambda e, d: setattr(e, "adresse", d["adresse"]) or e
        assert updater(1, update_cls(adresse="Rabat")).adresse == "Rabat"

        deleter(1)
        svc.repo.delete.side_effect = _pg_err("23001")
        with pytest.raises(ConflictError):
            deleter(1)


def test_livreur_service_crud_and_errors() -> None:
    db = MagicMock()
    svc = LivreurService(db)
    svc.repo = MagicMock()
    svc.repo.SORT_COLUMNS = {"id": "id"}
    svc.zone_repo = MagicMock()

    svc.repo.get_by_id.return_value = None
    with pytest.raises(EntityNotFoundError):
        svc.get_livreur(1)

    with pytest.raises(BusinessRuleError):
        svc.list_livreurs(PageParams(page=1, size=10, sort_by="bad"))
    svc.repo.list_paginated.return_value = ([], 0)
    assert svc.list_livreurs(PageParams(page=1, size=10)) == ([], 0)

    payload = LivreurCreate(
        nom="Tazi",
        prenom="Karim",
        email="k@smartlogi.ma",
        telephone="0611",
        adresse="Casa",
        vehicule="Moto",
        zone_id=3,
    )
    svc.repo.get_by_email.return_value = SimpleNamespace(id=2)
    with pytest.raises(ConflictError):
        svc.create_livreur(payload)

    svc.repo.get_by_email.return_value = None
    svc.zone_repo.get_by_id.return_value = None
    with pytest.raises(EntityNotFoundError):
        svc.create_livreur(payload)

    svc.zone_repo.get_by_id.return_value = SimpleNamespace(id=3)
    svc.repo.create.side_effect = lambda e: setattr(e, "id", 1) or e
    ent = svc.create_livreur(payload)
    assert ent.id == 1

    svc.repo.get_by_id.return_value = ent
    with pytest.raises(BusinessRuleError):
        svc.update_livreur(1, LivreurUpdate(vehicule=None))
    assert svc.update_livreur(1, LivreurUpdate()) is ent

    svc.repo.get_by_email.return_value = SimpleNamespace(id=99)
    with pytest.raises(ConflictError):
        svc.update_livreur(1, LivreurUpdate(email="dup@smartlogi.ma"))

    svc.repo.get_by_email.return_value = None
    svc.zone_repo.get_by_id.return_value = None
    with pytest.raises(EntityNotFoundError):
        svc.update_livreur(1, LivreurUpdate(zone_id=77))

    svc.zone_repo.get_by_id.return_value = SimpleNamespace(id=3)
    svc.repo.update.side_effect = lambda e, d: setattr(e, "vehicule", d["vehicule"]) or e
    assert svc.update_livreur(1, LivreurUpdate(vehicule="Camion")).vehicule == "Camion"

    svc.repo.update.side_effect = _pg_err("23505")
    with pytest.raises(ConflictError):
        svc.update_livreur(1, LivreurUpdate(vehicule="Camion"))

    svc.repo.create.side_effect = _pg_err("23505")
    with pytest.raises(ConflictError):
        svc.create_livreur(payload)

    svc.delete_livreur(1)
    svc.repo.delete.side_effect = _pg_err("23503")
    with pytest.raises(ConflictError):
        svc.delete_livreur(1)


def test_historique_service_and_ownership_checks() -> None:
    db = MagicMock()
    svc = HistoriqueService(db)
    svc.repo = MagicMock()
    svc.repo.SORT_COLUMNS = {"date_changement": "date_changement"}
    svc.colis_repo = MagicMock()

    svc.repo.get_by_id.return_value = None
    with pytest.raises(EntityNotFoundError):
        svc.get_historique(1)

    entry = SimpleNamespace(id=1)
    svc.repo.get_by_id.return_value = entry
    assert svc.get_historique(1) is entry

    with pytest.raises(BusinessRuleError):
        svc.list_historiques(PageParams(page=1, size=10, sort_by="bad"))

    svc.colis_repo.get_by_id.return_value = None
    with pytest.raises(EntityNotFoundError):
        svc.list_by_colis(10, PageParams(page=1, size=10))

    svc.colis_repo.get_by_id.return_value = SimpleNamespace(
        id=10,
        client_id=5,
        livreur_id=8,
    )
    wrong_client = Utilisateur(
        id=1,
        email="c@t.ma",
        hashed_password="h",
        role=RoleUtilisateur.CLIENT_EXPEDITEUR,
        client_id=99,
    )
    wrong_livreur = Utilisateur(
        id=2,
        email="l@t.ma",
        hashed_password="h",
        role=RoleUtilisateur.LIVREUR,
        livreur_id=99,
    )
    with pytest.raises(ForbiddenError):
        svc.list_by_colis(10, PageParams(page=1, size=10), current_user=wrong_client)
    with pytest.raises(ForbiddenError):
        svc.list_by_colis(10, PageParams(page=1, size=10), current_user=wrong_livreur)

    owner_client = Utilisateur(
        id=3,
        email="o@t.ma",
        hashed_password="h",
        role=RoleUtilisateur.CLIENT_EXPEDITEUR,
        client_id=5,
    )
    svc.repo.list_paginated.return_value = ([entry], 1)
    items, total = svc.list_by_colis(
        10,
        PageParams(page=1, size=10),
        current_user=owner_client,
    )
    assert total == 1 and items == [entry]


def test_chatbot_service_mock_transport_and_error_paths() -> None:
    now = datetime.now(UTC)

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Bearer secret-key"
        return httpx.Response(
            200,
            json={
                "model": "qwen-unit",
                "choices": [{"message": {"content": " Votre colis est en transit. "}}],
            },
        )

    svc = ChatbotService(
        MagicMock(),
        api_url="http://llm.local/v1/chat/completions",
        api_key="secret-key",
        model="qwen-unit",
        transport=httpx.MockTransport(handler),
    )
    svc.colis_service = MagicMock()
    svc.colis_service.get_suivi.return_value = (
        SimpleNamespace(
            id=1,
            statut=StatutColis.EN_TRANSIT,
            priorite="HAUTE",
            ville_destination="Rabat",
            created_at=now,
            updated_at=now,
        ),
        SimpleNamespace(nom="Agdal", code_postal="10090"),
        [
            SimpleNamespace(
                date_changement=now,
                statut_colis="EN_TRANSIT",
                commentaire="En route",
            )
        ],
    )

    resp = asyncio.run(svc.ask(ChatRequest(message="Où est mon colis ?", colis_id=1)))
    assert resp.reply == "Votre colis est en transit."
    assert resp.statut_colis == StatutColis.EN_TRANSIT
    assert resp.model == "qwen-unit"

    no_url = ChatbotService(MagicMock(), api_url="", model="m")
    with pytest.raises(ExternalServiceError):
        asyncio.run(no_url.ask(ChatRequest(message="Bonjour")))

    no_model = ChatbotService(MagicMock(), api_url="http://x", model="")
    with pytest.raises(ExternalServiceError):
        asyncio.run(no_model.ask(ChatRequest(message="Bonjour")))

    err_svc = ChatbotService(
        MagicMock(),
        api_url="http://llm.local/v1/chat/completions",
        model="m",
        transport=httpx.MockTransport(lambda _: httpx.Response(500, text="boom")),
    )
    with pytest.raises(ExternalServiceError):
        asyncio.run(err_svc.ask(ChatRequest(message="Bonjour")))
