import logging

import pytest
from fastapi.testclient import TestClient


def _create_deps(client: TestClient) -> dict:
    zone = client.post(
        "/api/v1/zones",
        json={"nom": "Maarif", "code_postal": "20100"},
    )
    assert zone.status_code == 201
    zone_data = zone.json()

    exp = client.post(
        "/api/v1/clients",
        json={
            "nom": "Alami",
            "prenom": "Youssef",
            "email": "youssef.alami@smartlogi.ma",
            "telephone": "0612345678",
            "adresse": "Casablanca",
        },
    )
    assert exp.status_code == 201

    dest = client.post(
        "/api/v1/destinataires",
        json={
            "nom": "Bennani",
            "prenom": "Sara",
            "email": "sara.bennani@smartlogi.ma",
            "telephone": "0698765432",
            "adresse": "Rabat",
        },
    )
    assert dest.status_code == 201

    livreur = client.post(
        "/api/v1/livreurs",
        json={
            "nom": "Tazi",
            "prenom": "Karim",
            "email": "karim.tazi@smartlogi.ma",
            "telephone": "0611223344",
            "adresse": "Casablanca",
            "vehicule": "Moto",
            "zone_id": zone_data["id"],
        },
    )
    assert livreur.status_code == 201

    return {
        "zone": zone_data,
        "client": exp.json(),
        "destinataire": dest.json(),
        "livreur": livreur.json(),
    }


def _create_colis(client: TestClient, deps: dict, **overrides: object) -> dict:
    payload: dict = {
        "description": "Carton fragile",
        "poids": 2.5,
        "priorite": "HAUTE",
        "ville_destination": "Rabat",
        "client_id": deps["client"]["id"],
        "destinataire_id": deps["destinataire"]["id"],
        "zone_id": deps["zone"]["id"],
    }
    payload.update(overrides)
    response = client.post("/api/v1/colis", json=payload)
    assert response.status_code == 201
    return response.json()


def test_create_colis_sets_cree_and_creates_initial_historique(
    client: TestClient,
) -> None:
    deps = _create_deps(client)
    response = client.post(
        "/api/v1/colis",
        json={
            "description": "  Carton fragile  ",
            "poids": 2.5,
            "priorite": " HAUTE ",
            "ville_destination": " Rabat ",
            "client_id": deps["client"]["id"],
            "destinataire_id": deps["destinataire"]["id"],
            "zone_id": deps["zone"]["id"],
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["id"] >= 1
    assert data["description"] == "Carton fragile"
    assert data["priorite"] == "HAUTE"
    assert data["ville_destination"] == "Rabat"
    assert data["statut"] == "CREE"
    assert data["livreur_id"] is None
    assert data["chemin_preuve_livraison"] is None

    hist = client.get(f"/api/v1/colis/{data['id']}/historique")
    assert hist.status_code == 200
    hist_data = hist.json()
    assert hist_data["total"] == 1
    assert hist_data["items"][0]["statut_colis"] == "CREE"
    assert hist_data["items"][0]["commentaire"] == "Colis créé"


def test_create_colis_with_livreur_and_proof(client: TestClient) -> None:
    deps = _create_deps(client)
    data = _create_colis(
        client,
        deps,
        livreur_id=deps["livreur"]["id"],
        chemin_preuve_livraison="/preuves/colis-1.png",
    )
    assert data["livreur_id"] == deps["livreur"]["id"]
    assert data["chemin_preuve_livraison"] == "/preuves/colis-1.png"


def test_create_colis_unknown_fk_returns_404(client: TestClient) -> None:
    deps = _create_deps(client)
    for field in ("client_id", "destinataire_id", "zone_id", "livreur_id"):
        payload = {
            "description": "Colis test",
            "poids": 1.0,
            "priorite": "NORMALE",
            "ville_destination": "Rabat",
            "client_id": deps["client"]["id"],
            "destinataire_id": deps["destinataire"]["id"],
            "zone_id": deps["zone"]["id"],
            field: 999999,
        }
        response = client.post("/api/v1/colis", json=payload)
        assert response.status_code == 404
        assert response.json()["code"] == "ENTITY_NOT_FOUND"


def test_create_colis_invalid_poids_and_payload_returns_422(
    client: TestClient,
) -> None:
    deps = _create_deps(client)
    for bad_poids in (0, -3.5):
        response = client.post(
            "/api/v1/colis",
            json={
                "description": "Colis invalide",
                "poids": bad_poids,
                "priorite": "NORMALE",
                "ville_destination": "Rabat",
                "client_id": deps["client"]["id"],
                "destinataire_id": deps["destinataire"]["id"],
                "zone_id": deps["zone"]["id"],
            },
        )
        assert response.status_code == 422
        assert response.json()["code"] == "VALIDATION_ERROR"


def test_get_colis_success_not_found_and_invalid_id(client: TestClient) -> None:
    deps = _create_deps(client)
    created = _create_colis(client, deps)
    colis_id = created["id"]

    ok = client.get(f"/api/v1/colis/{colis_id}")
    assert ok.status_code == 200
    assert ok.json()["id"] == colis_id

    missing = client.get("/api/v1/colis/999999")
    assert missing.status_code == 404
    assert missing.json()["code"] == "ENTITY_NOT_FOUND"

    invalid = client.get("/api/v1/colis/0")
    assert invalid.status_code == 422
    assert invalid.json()["code"] == "VALIDATION_ERROR"


def test_list_colis_pagination_sorting_and_filters(client: TestClient) -> None:
    deps = _create_deps(client)
    zone2 = client.post(
        "/api/v1/zones",
        json={"nom": "Agdal", "code_postal": "10090"},
    ).json()

    c1 = _create_colis(
        client,
        deps,
        description="Petit colis",
        poids=1.0,
        priorite="HAUTE",
        ville_destination="Rabat",
        zone_id=deps["zone"]["id"],
        livreur_id=deps["livreur"]["id"],
    )
    _create_colis(
        client,
        deps,
        description="Colis moyen",
        poids=5.0,
        priorite="NORMALE",
        ville_destination="Fes",
        zone_id=zone2["id"],
    )
    c3 = _create_colis(
        client,
        deps,
        description="Gros colis",
        poids=10.0,
        priorite="HAUTE",
        ville_destination="Rabat",
        zone_id=deps["zone"]["id"],
    )
    client.patch(f"/api/v1/colis/{c3['id']}/statut", json={"statut": "COLLECTE"})

    page1 = client.get("/api/v1/colis?page=1&size=2&sort_by=poids&order=desc")
    assert page1.status_code == 200
    data1 = page1.json()
    assert data1["total"] == 3
    assert data1["total_pages"] == 2
    assert [item["poids"] for item in data1["items"]] == [10.0, 5.0]

    by_text = client.get("/api/v1/colis?priorite=haute&ville_destination=rabat")
    assert by_text.status_code == 200
    assert by_text.json()["total"] == 2

    by_statut = client.get("/api/v1/colis?statut=COLLECTE")
    assert by_statut.status_code == 200
    assert [item["id"] for item in by_statut.json()["items"]] == [c3["id"]]

    by_fk = client.get(
        f"/api/v1/colis?zone_id={deps['zone']['id']}&livreur_id={deps['livreur']['id']}"
    )
    assert by_fk.status_code == 200
    assert [item["id"] for item in by_fk.json()["items"]] == [c1["id"]]


def test_list_colis_invalid_sort_by_returns_400(client: TestClient) -> None:
    response = client.get("/api/v1/colis?sort_by=inexistant")
    assert response.status_code == 400
    assert response.json()["code"] == "BUSINESS_RULE_VIOLATION"


def test_update_colis_partial_empty_and_detach_livreur(client: TestClient) -> None:
    deps = _create_deps(client)
    created = _create_colis(
        client,
        deps,
        livreur_id=deps["livreur"]["id"],
        chemin_preuve_livraison="/preuves/init.png",
    )
    colis_id = created["id"]

    patched = client.patch(
        f"/api/v1/colis/{colis_id}",
        json={"description": "Carton renforcé", "poids": 4.2},
    )
    assert patched.status_code == 200
    assert patched.json()["description"] == "Carton renforcé"
    assert patched.json()["poids"] == 4.2
    assert patched.json()["livreur_id"] == deps["livreur"]["id"]

    empty = client.patch(f"/api/v1/colis/{colis_id}", json={})
    assert empty.status_code == 200
    assert empty.json()["poids"] == 4.2

    detached = client.patch(
        f"/api/v1/colis/{colis_id}",
        json={"livreur_id": None, "chemin_preuve_livraison": None},
    )
    assert detached.status_code == 200
    assert detached.json()["livreur_id"] is None
    assert detached.json()["chemin_preuve_livraison"] is None


def test_update_colis_null_non_nullable_field_returns_400(
    client: TestClient,
) -> None:
    deps = _create_deps(client)
    created = _create_colis(client, deps)
    colis_id = created["id"]

    response = client.patch(f"/api/v1/colis/{colis_id}", json={"poids": None})
    assert response.status_code == 400
    assert response.json()["code"] == "BUSINESS_RULE_VIOLATION"


def test_update_colis_unknown_fk_returns_404(client: TestClient) -> None:
    deps = _create_deps(client)
    created = _create_colis(client, deps)
    colis_id = created["id"]

    for field in ("client_id", "destinataire_id", "zone_id", "livreur_id"):
        response = client.patch(f"/api/v1/colis/{colis_id}", json={field: 999999})
        assert response.status_code == 404
        assert response.json()["code"] == "ENTITY_NOT_FOUND"


def test_change_statut_full_lifecycle_and_historique(client: TestClient) -> None:
    deps = _create_deps(client)
    created = _create_colis(client, deps)
    colis_id = created["id"]

    steps = [
        ("COLLECTE", "  Ramassage effectué  "),
        ("EN_STOCK", "   "),
        ("EN_TRANSIT", None),
        ("LIVRE", "Remis au destinataire"),
    ]
    for statut, commentaire in steps:
        payload: dict = {"statut": statut}
        if commentaire is not None:
            payload["commentaire"] = commentaire
        res = client.patch(f"/api/v1/colis/{colis_id}/statut", json=payload)
        assert res.status_code == 200
        assert res.json()["statut"] == statut

    hist = client.get(f"/api/v1/colis/{colis_id}/historique?sort_by=id&order=asc")
    assert hist.status_code == 200
    hist_data = hist.json()
    assert hist_data["total"] == 5
    assert [item["statut_colis"] for item in hist_data["items"]] == [
        "CREE",
        "COLLECTE",
        "EN_STOCK",
        "EN_TRANSIT",
        "LIVRE",
    ]
    assert [item["commentaire"] for item in hist_data["items"]] == [
        "Colis créé",
        "Ramassage effectué",
        None,
        None,
        "Remis au destinataire",
    ]


def test_change_statut_same_invalid_and_from_livre_returns_400(
    client: TestClient,
) -> None:
    deps = _create_deps(client)
    created = _create_colis(client, deps)
    colis_id = created["id"]

    same = client.patch(f"/api/v1/colis/{colis_id}/statut", json={"statut": "CREE"})
    assert same.status_code == 400
    assert same.json()["code"] == "BUSINESS_RULE_VIOLATION"

    skip = client.patch(f"/api/v1/colis/{colis_id}/statut", json={"statut": "EN_STOCK"})
    assert skip.status_code == 400
    assert skip.json()["code"] == "BUSINESS_RULE_VIOLATION"

    for next_statut in ("COLLECTE", "EN_STOCK", "EN_TRANSIT", "LIVRE"):
        ok = client.patch(
            f"/api/v1/colis/{colis_id}/statut",
            json={"statut": next_statut},
        )
        assert ok.status_code == 200

    after_delivered = client.patch(
        f"/api/v1/colis/{colis_id}/statut",
        json={"statut": "EN_TRANSIT"},
    )
    assert after_delivered.status_code == 400
    assert after_delivered.json()["code"] == "BUSINESS_RULE_VIOLATION"


def test_delete_colis_cascades_historique(client: TestClient) -> None:
    deps = _create_deps(client)
    created = _create_colis(client, deps)
    colis_id = created["id"]

    client.patch(f"/api/v1/colis/{colis_id}/statut", json={"statut": "COLLECTE"})
    before = client.get(f"/api/v1/historique?colis_id={colis_id}")
    assert before.status_code == 200
    assert before.json()["total"] == 2

    deleted = client.delete(f"/api/v1/colis/{colis_id}")
    assert deleted.status_code == 204
    assert deleted.content == b""

    assert client.get(f"/api/v1/colis/{colis_id}").status_code == 404
    assert client.get(f"/api/v1/colis/{colis_id}/historique").status_code == 404

    after = client.get(f"/api/v1/historique?colis_id={colis_id}")
    assert after.status_code == 200
    assert after.json()["total"] == 0
    assert after.json()["items"] == []


def test_delete_referenced_client_destinataire_zone_returns_409(
    client: TestClient,
) -> None:
    deps = _create_deps(client)
    created = _create_colis(client, deps)
    colis_id = created["id"]

    for path in (
        f"/api/v1/clients/{deps['client']['id']}",
        f"/api/v1/destinataires/{deps['destinataire']['id']}",
        f"/api/v1/zones/{deps['zone']['id']}",
    ):
        response = client.delete(path)
        assert response.status_code == 409
        assert response.json()["code"] == "CONFLICT"

    still_there = client.get(f"/api/v1/colis/{colis_id}")
    assert still_there.status_code == 200


def test_delete_livreur_sets_colis_livreur_id_null(client: TestClient) -> None:
    deps = _create_deps(client)
    created = _create_colis(client, deps, livreur_id=deps["livreur"]["id"])
    colis_id = created["id"]

    deleted = client.delete(f"/api/v1/livreurs/{deps['livreur']['id']}")
    assert deleted.status_code == 204

    colis = client.get(f"/api/v1/colis/{colis_id}")
    assert colis.status_code == 200
    assert colis.json()["livreur_id"] is None


def test_list_colis_search_combined_with_filters(client: TestClient) -> None:
    deps = _create_deps(client)
    c1 = _create_colis(
        client,
        deps,
        description="Laptop Dell XPS",
        priorite="URGENTE",
        ville_destination="Casablanca",
    )
    _create_colis(
        client,
        deps,
        description="Chargeur telephone",
        priorite="NORMALE",
        ville_destination="Rabat",
    )
    _create_colis(
        client,
        deps,
        description="Laptop HP 100%_ok",
        priorite="NORMALE",
        ville_destination="Casablanca",
    )

    by_desc = client.get("/api/v1/colis?search=laptop")
    assert by_desc.status_code == 200
    assert by_desc.json()["total"] == 2

    combined = client.get("/api/v1/colis?search=laptop&priorite=urgente")
    assert combined.status_code == 200
    assert combined.json()["total"] == 1
    assert combined.json()["items"][0]["id"] == c1["id"]

    by_ville = client.get("/api/v1/colis?search=rabat")
    assert by_ville.status_code == 200
    assert by_ville.json()["total"] == 1

    wildcard = client.get("/api/v1/colis?search=100%25_ok")
    assert wildcard.status_code == 200
    assert wildcard.json()["total"] == 1
    assert client.get("/api/v1/colis?search=   ").json()["total"] == 3


def test_assign_livreur_success_reassign_and_logs(
    client: TestClient,
    caplog: pytest.LogCaptureFixture,
) -> None:
    deps = _create_deps(client)
    colis = _create_colis(client, deps)
    second_livreur = client.post(
        "/api/v1/livreurs",
        json={
            "nom": "Idrissi",
            "prenom": "Omar",
            "email": "omar.idrissi@smartlogi.ma",
            "telephone": "0622334455",
            "adresse": "Casablanca",
            "vehicule": "Camionnette",
            "zone_id": deps["zone"]["id"],
        },
    ).json()

    with caplog.at_level(logging.INFO, logger="app.modules.colis"):
        res = client.patch(
            f"/api/v1/colis/{colis['id']}/assigner",
            json={"livreur_id": deps["livreur"]["id"]},
        )
    assert res.status_code == 200
    assert res.json()["livreur_id"] == deps["livreur"]["id"]
    assert "Colis assigné:" in caplog.text

    reassigned = client.patch(
        f"/api/v1/colis/{colis['id']}/assigner",
        json={"livreur_id": second_livreur["id"]},
    )
    assert reassigned.status_code == 200
    assert reassigned.json()["livreur_id"] == second_livreur["id"]


def test_assign_livreur_unknown_colis_or_livreur_returns_404(
    client: TestClient,
) -> None:
    deps = _create_deps(client)
    colis = _create_colis(client, deps)

    missing_colis = client.patch(
        "/api/v1/colis/999999/assigner",
        json={"livreur_id": deps["livreur"]["id"]},
    )
    assert missing_colis.status_code == 404
    assert missing_colis.json()["code"] == "ENTITY_NOT_FOUND"

    missing_livreur = client.patch(
        f"/api/v1/colis/{colis['id']}/assigner",
        json={"livreur_id": 999999},
    )
    assert missing_livreur.status_code == 404
    assert missing_livreur.json()["code"] == "ENTITY_NOT_FOUND"


def test_assign_livreur_wrong_zone_or_without_zone_returns_400(
    client: TestClient,
) -> None:
    deps = _create_deps(client)
    colis = _create_colis(client, deps)
    other_zone = client.post(
        "/api/v1/zones",
        json={"nom": "Agdal", "code_postal": "10090"},
    ).json()
    other_livreur = client.post(
        "/api/v1/livreurs",
        json={
            "nom": "Fassi",
            "prenom": "Nabil",
            "email": "nabil.fassi@smartlogi.ma",
            "telephone": "0633445566",
            "adresse": "Rabat",
            "vehicule": "Moto",
            "zone_id": other_zone["id"],
        },
    ).json()
    no_zone_livreur = client.post(
        "/api/v1/livreurs",
        json={
            "nom": "Kabbaj",
            "prenom": "Amine",
            "email": "amine.kabbaj@smartlogi.ma",
            "telephone": "0644556677",
            "adresse": "Casablanca",
            "vehicule": "Scooter",
        },
    ).json()

    for bad_livreur in (other_livreur, no_zone_livreur):
        res = client.patch(
            f"/api/v1/colis/{colis['id']}/assigner",
            json={"livreur_id": bad_livreur["id"]},
        )
        assert res.status_code == 400
        assert res.json()["code"] == "BUSINESS_RULE_VIOLATION"


def test_assign_livreur_delivered_colis_returns_400(
    client: TestClient,
) -> None:
    deps = _create_deps(client)
    colis = _create_colis(client, deps)
    for statut in ("COLLECTE", "EN_STOCK", "EN_TRANSIT", "LIVRE"):
        client.patch(
            f"/api/v1/colis/{colis['id']}/statut",
            json={"statut": statut},
        )

    res = client.patch(
        f"/api/v1/colis/{colis['id']}/assigner",
        json={"livreur_id": deps["livreur"]["id"]},
    )
    assert res.status_code == 400
    assert res.json()["code"] == "BUSINESS_RULE_VIOLATION"


def test_get_colis_suivi_returns_minimal_view_and_ordered_timeline(
    client: TestClient,
) -> None:
    deps = _create_deps(client)
    colis = _create_colis(client, deps, livreur_id=deps["livreur"]["id"])
    client.patch(
        f"/api/v1/colis/{colis['id']}/statut",
        json={"statut": "COLLECTE", "commentaire": "Ramassé"},
    )
    client.patch(
        f"/api/v1/colis/{colis['id']}/statut",
        json={"statut": "EN_STOCK"},
    )

    res = client.get(f"/api/v1/colis/{colis['id']}/suivi")
    assert res.status_code == 200
    data = res.json()
    assert set(data.keys()) == {
        "id",
        "statut",
        "priorite",
        "ville_destination",
        "zone_nom",
        "zone_code_postal",
        "created_at",
        "updated_at",
        "historique",
    }
    assert data["statut"] == "EN_STOCK"
    assert data["zone_nom"] == "Maarif"
    assert data["zone_code_postal"] == "20100"
    assert [item["statut_colis"] for item in data["historique"]] == [
        "CREE",
        "COLLECTE",
        "EN_STOCK",
    ]
    assert [item["commentaire"] for item in data["historique"]] == [
        "Colis créé",
        "Ramassé",
        None,
    ]
    for item in data["historique"]:
        assert set(item.keys()) == {"statut_colis", "date_changement", "commentaire"}

    assert client.get("/api/v1/colis/999999/suivi").status_code == 404
    assert client.get("/api/v1/colis/0/suivi").status_code == 422
