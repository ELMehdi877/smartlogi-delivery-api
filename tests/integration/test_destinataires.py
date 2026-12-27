from fastapi.testclient import TestClient


def _create_destinataire(
    client: TestClient,
    nom: str = "Bennani",
    prenom: str = "Sara",
    email: str = "sara.bennani@smartlogi.ma",
    telephone: str = "0698765432",
    adresse: str = "Rabat",
) -> dict:
    response = client.post(
        "/api/v1/destinataires",
        json={
            "nom": nom,
            "prenom": prenom,
            "email": email,
            "telephone": telephone,
            "adresse": adresse,
        },
    )
    assert response.status_code == 201
    return response.json()


def test_create_destinataire_strips_and_lowercases_email(client: TestClient) -> None:
    response = client.post(
        "/api/v1/destinataires",
        json={
            "nom": "  Bennani  ",
            "prenom": "  Sara ",
            "email": "  Sara.Bennani@SmartLogi.MA  ",
            "telephone": " 0698765432 ",
            "adresse": " Rabat ",
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["id"] >= 1
    assert data["nom"] == "Bennani"
    assert data["prenom"] == "Sara"
    assert data["email"] == "sara.bennani@smartlogi.ma"
    assert data["telephone"] == "0698765432"
    assert data["adresse"] == "Rabat"
    assert data["created_at"] is not None
    assert data["updated_at"] is not None


def test_create_destinataire_duplicate_email_case_insensitive_returns_409(
    client: TestClient,
) -> None:
    _create_destinataire(client, email="sara.bennani@smartlogi.ma")

    response = client.post(
        "/api/v1/destinataires",
        json={
            "nom": "Autre",
            "prenom": "Dest",
            "email": "SARA.BENNANI@SMARTLOGI.MA",
            "telephone": "0600000000",
            "adresse": "Tanger",
        },
    )
    assert response.status_code == 409
    assert response.json()["code"] == "CONFLICT"


def test_create_destinataire_invalid_email_returns_422(client: TestClient) -> None:
    for bad_email in ("invalide@domaine", "user..name@smartlogi.ma"):
        response = client.post(
            "/api/v1/destinataires",
            json={
                "nom": "Bennani",
                "prenom": "Sara",
                "email": bad_email,
                "telephone": "0698765432",
                "adresse": "Rabat",
            },
        )
        assert response.status_code == 422
        assert response.json()["code"] == "VALIDATION_ERROR"


def test_get_destinataire_success_not_found_and_invalid_id(client: TestClient) -> None:
    created = _create_destinataire(client)
    dest_id = created["id"]

    ok = client.get(f"/api/v1/destinataires/{dest_id}")
    assert ok.status_code == 200
    assert ok.json()["email"] == "sara.bennani@smartlogi.ma"

    missing = client.get("/api/v1/destinataires/999999")
    assert missing.status_code == 404
    assert missing.json()["code"] == "ENTITY_NOT_FOUND"

    invalid = client.get("/api/v1/destinataires/0")
    assert invalid.status_code == 422
    assert invalid.json()["code"] == "VALIDATION_ERROR"


def test_list_destinataires_pagination_and_sorting(client: TestClient) -> None:
    _create_destinataire(client, nom="Zidane", email="z@smartlogi.ma")
    _create_destinataire(client, nom="Alami", email="a@smartlogi.ma")
    _create_destinataire(client, nom="Bennani", email="b@smartlogi.ma")

    page1 = client.get("/api/v1/destinataires?page=1&size=2&sort_by=nom&order=asc")
    assert page1.status_code == 200
    data1 = page1.json()
    assert data1["total"] == 3
    assert data1["page"] == 1
    assert data1["size"] == 2
    assert data1["total_pages"] == 2
    assert [item["nom"] for item in data1["items"]] == ["Alami", "Bennani"]

    page2 = client.get("/api/v1/destinataires?page=2&size=2&sort_by=nom&order=asc")
    assert page2.status_code == 200
    assert [item["nom"] for item in page2.json()["items"]] == ["Zidane"]

    desc_res = client.get("/api/v1/destinataires?page=1&size=2&sort_by=nom&order=desc")
    assert desc_res.status_code == 200
    assert [item["nom"] for item in desc_res.json()["items"]] == ["Zidane", "Bennani"]


def test_list_destinataires_invalid_sort_by_returns_400(client: TestClient) -> None:
    response = client.get("/api/v1/destinataires?sort_by=inexistant")
    assert response.status_code == 400
    assert response.json()["code"] == "BUSINESS_RULE_VIOLATION"


def test_update_destinataire_partial_empty_and_same_email(client: TestClient) -> None:
    created = _create_destinataire(client, email="sara.bennani@smartlogi.ma")
    dest_id = created["id"]

    patched = client.patch(
        f"/api/v1/destinataires/{dest_id}",
        json={"adresse": "Fes", "email": "SARA.NEW@SmartLogi.MA"},
    )
    assert patched.status_code == 200
    assert patched.json()["adresse"] == "Fes"
    assert patched.json()["email"] == "sara.new@smartlogi.ma"

    empty = client.patch(f"/api/v1/destinataires/{dest_id}", json={})
    assert empty.status_code == 200
    assert empty.json()["email"] == "sara.new@smartlogi.ma"

    same = client.patch(
        f"/api/v1/destinataires/{dest_id}",
        json={"email": "sara.new@smartlogi.ma"},
    )
    assert same.status_code == 200
    assert same.json()["email"] == "sara.new@smartlogi.ma"


def test_update_destinataire_null_field_returns_400(client: TestClient) -> None:
    created = _create_destinataire(client)
    dest_id = created["id"]

    response = client.patch(f"/api/v1/destinataires/{dest_id}", json={"nom": None})
    assert response.status_code == 400
    assert response.json()["code"] == "BUSINESS_RULE_VIOLATION"


def test_update_destinataire_duplicate_email_returns_409(client: TestClient) -> None:
    first = _create_destinataire(client, email="first@smartlogi.ma")
    _create_destinataire(client, email="second@smartlogi.ma")

    response = client.patch(
        f"/api/v1/destinataires/{first['id']}",
        json={"email": "SECOND@smartlogi.ma"},
    )
    assert response.status_code == 409
    assert response.json()["code"] == "CONFLICT"


def test_delete_destinataire_and_not_found(client: TestClient) -> None:
    created = _create_destinataire(client)
    dest_id = created["id"]

    deleted = client.delete(f"/api/v1/destinataires/{dest_id}")
    assert deleted.status_code == 204
    assert deleted.content == b""

    missing_get = client.get(f"/api/v1/destinataires/{dest_id}")
    assert missing_get.status_code == 404
    assert missing_get.json()["code"] == "ENTITY_NOT_FOUND"

    missing_del = client.delete(f"/api/v1/destinataires/{dest_id}")
    assert missing_del.status_code == 404
    assert missing_del.json()["code"] == "ENTITY_NOT_FOUND"


def test_list_destinataires_search_by_keyword(client: TestClient) -> None:
    _create_destinataire(
        client,
        nom="Bennani",
        email="bennani@smartlogi.ma",
        telephone="0655443322",
        adresse="Rabat",
    )
    _create_destinataire(
        client,
        nom="Fassi",
        email="fassi@smartlogi.ma",
        telephone="0611112222",
        adresse="Fes",
    )

    assert client.get("/api/v1/destinataires?search=065544").json()["total"] == 1
    assert client.get("/api/v1/destinataires?search=fes").json()["total"] == 1
    assert client.get("/api/v1/destinataires?search=bennani").json()["total"] == 1
    assert client.get("/api/v1/destinataires?search=inexistant").json()["total"] == 0
