from fastapi.testclient import TestClient


def _create_colis_with_transitions(client: TestClient, email_suffix: str) -> dict:
    zone = client.post(
        "/api/v1/zones",
        json={"nom": f"Zone-{email_suffix}", "code_postal": "20100"},
    ).json()
    exp = client.post(
        "/api/v1/clients",
        json={
            "nom": "Alami",
            "prenom": "Youssef",
            "email": f"client-{email_suffix}@smartlogi.ma",
            "telephone": "0612345678",
            "adresse": "Casablanca",
        },
    ).json()
    dest = client.post(
        "/api/v1/destinataires",
        json={
            "nom": "Bennani",
            "prenom": "Sara",
            "email": f"dest-{email_suffix}@smartlogi.ma",
            "telephone": "0698765432",
            "adresse": "Rabat",
        },
    ).json()
    colis = client.post(
        "/api/v1/colis",
        json={
            "description": f"Colis {email_suffix}",
            "poids": 1.5,
            "priorite": "NORMALE",
            "ville_destination": "Rabat",
            "client_id": exp["id"],
            "destinataire_id": dest["id"],
            "zone_id": zone["id"],
        },
    )
    assert colis.status_code == 201
    return colis.json()


def test_list_historiques_filters_by_colis_and_statut_case_insensitive(
    client: TestClient,
) -> None:
    c1 = _create_colis_with_transitions(client, "1")
    c2 = _create_colis_with_transitions(client, "2")

    client.patch(f"/api/v1/colis/{c1['id']}/statut", json={"statut": "COLLECTE"})
    client.patch(f"/api/v1/colis/{c1['id']}/statut", json={"statut": "EN_STOCK"})
    client.patch(f"/api/v1/colis/{c2['id']}/statut", json={"statut": "COLLECTE"})

    by_colis = client.get(f"/api/v1/historique?colis_id={c1['id']}")
    assert by_colis.status_code == 200
    assert by_colis.json()["total"] == 3

    by_statut = client.get("/api/v1/historique?statut_colis=collecte")
    assert by_statut.status_code == 200
    assert by_statut.json()["total"] == 2
    assert all(item["statut_colis"] == "COLLECTE" for item in by_statut.json()["items"])

    combined = client.get(
        f"/api/v1/historique?colis_id={c1['id']}&statut_colis=en_stock"
    )
    assert combined.status_code == 200
    assert combined.json()["total"] == 1
    assert combined.json()["items"][0]["statut_colis"] == "EN_STOCK"


def test_list_historiques_pagination_and_sorting(client: TestClient) -> None:
    colis = _create_colis_with_transitions(client, "pag")
    client.patch(f"/api/v1/colis/{colis['id']}/statut", json={"statut": "COLLECTE"})
    client.patch(f"/api/v1/colis/{colis['id']}/statut", json={"statut": "EN_STOCK"})

    page1 = client.get(
        f"/api/v1/historique?colis_id={colis['id']}&page=1&size=2&order=asc"
    )
    assert page1.status_code == 200
    data1 = page1.json()
    assert data1["total"] == 3
    assert data1["total_pages"] == 2
    assert [item["statut_colis"] for item in data1["items"]] == ["CREE", "COLLECTE"]

    desc_res = client.get(
        f"/api/v1/historique?colis_id={colis['id']}&sort_by=date_changement&order=desc"
    )
    assert desc_res.status_code == 200
    assert [item["statut_colis"] for item in desc_res.json()["items"]] == [
        "EN_STOCK",
        "COLLECTE",
        "CREE",
    ]


def test_list_historiques_invalid_sort_by_returns_400(client: TestClient) -> None:
    response = client.get("/api/v1/historique?sort_by=inexistant")
    assert response.status_code == 400
    assert response.json()["code"] == "BUSINESS_RULE_VIOLATION"


def test_get_historique_success_not_found_and_invalid_id(client: TestClient) -> None:
    colis = _create_colis_with_transitions(client, "get")
    entries = client.get(f"/api/v1/colis/{colis['id']}/historique").json()["items"]
    hist_id = entries[0]["id"]

    ok = client.get(f"/api/v1/historique/{hist_id}")
    assert ok.status_code == 200
    assert ok.json()["id"] == hist_id
    assert ok.json()["colis_id"] == colis["id"]

    missing = client.get("/api/v1/historique/999999")
    assert missing.status_code == 404
    assert missing.json()["code"] == "ENTITY_NOT_FOUND"

    invalid = client.get("/api/v1/historique/0")
    assert invalid.status_code == 422
    assert invalid.json()["code"] == "VALIDATION_ERROR"


def test_list_colis_historique_unknown_colis_returns_404(client: TestClient) -> None:
    response = client.get("/api/v1/colis/999999/historique")
    assert response.status_code == 404
    assert response.json()["code"] == "ENTITY_NOT_FOUND"
