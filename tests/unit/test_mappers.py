from datetime import UTC, datetime

import pytest

from app.modules.auth import mapper as auth_mapper
from app.modules.auth.models import RoleUtilisateur
from app.modules.auth.schemas import RegisterClientRequest, RegisterLivreurRequest
from app.modules.clients import mapper as client_mapper
from app.modules.clients.schemas import ClientCreate
from app.modules.colis import mapper as colis_mapper
from app.modules.colis.models import StatutColis
from app.modules.colis.schemas import ColisCreate
from app.modules.destinataires import mapper as dest_mapper
from app.modules.destinataires.schemas import DestinataireCreate
from app.modules.historique import mapper as hist_mapper
from app.modules.livreurs import mapper as livreur_mapper
from app.modules.livreurs.schemas import LivreurCreate
from app.modules.zones import mapper as zone_mapper
from app.modules.zones.schemas import ZoneCreate


def test_zone_mapper_round_trip() -> None:
    now = datetime.now(UTC)
    entity = zone_mapper.to_entity(ZoneCreate(nom="Maarif", code_postal="20100"))
    entity.id = 1
    entity.created_at = now
    entity.updated_at = now

    read = zone_mapper.to_read(entity)
    assert read.id == 1
    assert read.nom == "Maarif"
    assert read.code_postal == "20100"
    assert len(zone_mapper.to_read_list([entity])) == 1


def test_client_and_destinataire_mappers_round_trip() -> None:
    now = datetime.now(UTC)
    c_entity = client_mapper.to_entity(
        ClientCreate(
            nom="Alami",
            prenom="Youssef",
            email="Youssef@Test.ma",
            telephone="0600000001",
            adresse="Casablanca",
        )
    )
    c_entity.id = 3
    c_entity.created_at = now
    c_entity.updated_at = now
    c_read = client_mapper.to_read(c_entity)
    assert c_read.email == "youssef@test.ma"
    assert len(client_mapper.to_read_list([c_entity])) == 1

    d_entity = dest_mapper.to_entity(
        DestinataireCreate(
            nom="Bennani",
            prenom="Sara",
            email="Sara@Test.ma",
            telephone="0600000002",
            adresse="Rabat",
        )
    )
    d_entity.id = 4
    d_entity.created_at = now
    d_entity.updated_at = now
    d_read = dest_mapper.to_read(d_entity)
    assert d_read.email == "sara@test.ma"
    assert len(dest_mapper.to_read_list([d_entity])) == 1


def test_livreur_and_historique_mappers_round_trip() -> None:
    now = datetime.now(UTC)
    l_entity = livreur_mapper.to_entity(
        LivreurCreate(
            nom="Tazi",
            prenom="Karim",
            email="Karim@Test.ma",
            telephone="0611223344",
            adresse="Casablanca",
            vehicule="Fourgon",
            zone_id=2,
        )
    )
    l_entity.id = 7
    l_entity.created_at = now
    l_entity.updated_at = now
    l_read = livreur_mapper.to_read(l_entity)
    assert l_read.vehicule == "Fourgon"
    assert l_read.zone_id == 2
    assert len(livreur_mapper.to_read_list([l_entity])) == 1

    h_entity = hist_mapper.to_entity(
        colis_id=10,
        statut_colis="COLLECTE",
        commentaire="Ramassé",
    )
    h_entity.id = 99
    h_entity.date_changement = now
    h_read = hist_mapper.to_read(h_entity)
    assert h_read.id == 99
    assert h_read.statut_colis == "COLLECTE"
    assert len(hist_mapper.to_read_list([h_entity])) == 1


def test_auth_mapper_entities_and_read_exclude_password() -> None:
    now = datetime.now(UTC)
    reg_client = RegisterClientRequest(
        nom="  Idrissi ",
        prenom=" Salma ",
        email="Salma@Test.ma",
        telephone=" 0612345678 ",
        adresse=" Marrakech ",
        password="StrongPassword123!",
    )
    client_entity = auth_mapper.to_client_entity(reg_client)
    assert client_entity.nom == "Idrissi"
    assert client_entity.email == "salma@test.ma"

    reg_livreur = RegisterLivreurRequest(
        nom="Fassi",
        prenom="Omar",
        email="Omar@Test.ma",
        telephone="0622334455",
        adresse="Fès",
        vehicule="Moto",
        zone_id=1,
        password="StrongPassword123!",
    )
    livreur_entity = auth_mapper.to_livreur_entity(reg_livreur)
    assert livreur_entity.vehicule == "Moto"
    assert livreur_entity.zone_id == 1

    user = auth_mapper.to_user_entity(
        email="salma@test.ma",
        hashed_password="$argon2id$hashed",
        role=RoleUtilisateur.CLIENT_EXPEDITEUR,
        client_id=5,
    )
    user.id = 12
    user.created_at = now
    user.updated_at = now

    user_read = auth_mapper.to_read(user)
    dumped = user_read.model_dump()
    assert dumped["id"] == 12
    assert dumped["role"] == RoleUtilisateur.CLIENT_EXPEDITEUR
    assert dumped["client_id"] == 5
    assert "hashed_password" not in dumped
    assert "password" not in dumped


def test_colis_mapper_suivi_and_public_statut_hide_sensitive_fields() -> None:
    now = datetime.now(UTC)
    payload_no_client = ColisCreate(
        description="Ordinateur portable",
        poids=2.2,
        priorite="HAUTE",
        ville_destination="Tanger",
        destinataire_id=4,
        zone_id=1,
    )
    with pytest.raises(ValueError):
        colis_mapper.to_entity(payload_no_client)

    colis = colis_mapper.to_entity(payload_no_client, client_id=8)
    colis.id = 21
    colis.created_at = now
    colis.updated_at = now

    read = colis_mapper.to_read(colis)
    assert read.client_id == 8
    assert read.statut == StatutColis.CREE
    assert len(colis_mapper.to_read_list([colis])) == 1

    zone = zone_mapper.to_entity(ZoneCreate(nom="Tanger Centre", code_postal="90000"))
    step = hist_mapper.to_entity(21, "CREE", "Colis créé")
    step.date_changement = now
    suivi = colis_mapper.to_suivi_read(colis, zone, [step])
    assert suivi.zone_nom == "Tanger Centre"
    assert len(suivi.historique) == 1

    public_view = colis_mapper.to_public_statut_read(colis)
    public_dict = public_view.model_dump()
    assert set(public_dict.keys()) == {"statut", "updated_at", "ville_destination"}
    assert public_dict["statut"] == StatutColis.CREE
    assert public_dict["ville_destination"] == "Tanger"
