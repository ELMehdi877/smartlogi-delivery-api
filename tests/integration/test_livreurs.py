from fastapi.testclient import TestClient


def _create_zone(client: TestClient, nom: str, code_postal: str) -> dict:
    response = client.post(
        "/api/v1/zones",
        json={"nom": nom, "code_postal": code_postal},
    )
    assert response.status_code == 201
    return response.json()


def _create_livreur(
    client: TestClient,
    nom: str = "Tazi",
    prenom: str = "Karim",
    email: str = "karim.tazi@smartlogi.ma",
    telephone: str = "0611223344",
    adresse: str = "Casablanca",
    vehicule: str = "Moto",
    zone_id: int | None = None,
) -> dict:
    payload: dict = {
        "nom": nom,
        "prenom": prenom,
        "email": email,
        "telephone": telephone,
        "adresse": adresse,
        "vehicule": vehicule,
    }
    if zone_id is not None:
        payload["zone_id"] = zone_id
    response = client.post("/api/v1/livreurs", json=payload)
    assert response.status_code == 201
    return response.json()


def test_create_livreur_without_zone_normalizes_email(client: TestClient) -> None:
    response = client.post(
        "/api/v1/livreurs",
        json={
            "nom": "  Tazi ",
            "prenom": " Karim ",
            "email": "  Karim.Tazi@SmartLogi.MA ",
            "telephone": " 0611223344 ",
            "adresse": " Casablanca ",
            "vehicule": " Moto ",
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["id"] >= 1
    assert data["nom"] == "Tazi"
    assert data["email"] == "karim.tazi@smartlogi.ma"
    assert data["vehicule"] == "Moto"
    assert data["zone_id"] is None
    assert data["created_at"] is not None
    assert data["updated_at"] is not None


def test_create_livreur_with_existing_zone(client: TestClient) -> None:
    zone = _create_zone(client, nom="Maarif", code_postal="20100")
    data = _create_livreur(client, zone_id=zone["id"])
    assert data["zone_id"] == zone["id"]


def test_create_livreur_unknown_zone_returns_404(client: TestClient) -> None:
    response = client.post(
        "/api/v1/livreurs",
        json={
            "nom": "Tazi",
            "prenom": "Karim",
            "email": "karim.tazi@smartlogi.ma",
            "telephone": "0611223344",
            "adresse": "Casablanca",
            "vehicule": "Moto",
            "zone_id": 999999,
        },
    )
    assert response.status_code == 404
    assert response.json()["code"] == "ENTITY_NOT_FOUND"


def test_create_livreur_duplicate_email_case_insensitive_returns_409(
    client: TestClient,
) -> None:
    _create_livreur(client, email="karim.tazi@smartlogi.ma")

    response = client.post(
        "/api/v1/livreurs",
        json={
            "nom": "Autre",
            "prenom": "Livreur",
            "email": "KARIM.TAZI@SMARTLOGI.MA",
            "telephone": "0600000000",
            "adresse": "Rabat",
            "vehicule": "Camionnette",
        },
    )
    assert response.status_code == 409
    assert response.json()["code"] == "CONFLICT"


def test_create_livreur_invalid_email_and_zone_id_return_422(
    client: TestClient,
) -> None:
    bad_email = client.post(
        "/api/v1/livreurs",
        json={
            "nom": "Tazi",
            "prenom": "Karim",
            "email": "invalide@domaine",
            "telephone": "0611223344",
            "adresse": "Casablanca",
            "vehicule": "Moto",
        },
    )
    assert bad_email.status_code == 422
    assert bad_email.json()["code"] == "VALIDATION_ERROR"

    bad_zone = client.post(
        "/api/v1/livreurs",
        json={
            "nom": "Tazi",
            "prenom": "Karim",
            "email": "karim.tazi@smartlogi.ma",
            "telephone": "0611223344",
            "adresse": "Casablanca",
            "vehicule": "Moto",
            "zone_id": 0,
        },
    )
    assert bad_zone.status_code == 422
    assert bad_zone.json()["code"] == "VALIDATION_ERROR"


def test_get_livreur_success_not_found_and_invalid_id(client: TestClient) -> None:
    created = _create_livreur(client)
    livreur_id = created["id"]

    ok = client.get(f"/api/v1/livreurs/{livreur_id}")
    assert ok.status_code == 200
    assert ok.json()["email"] == "karim.tazi@smartlogi.ma"

    missing = client.get("/api/v1/livreurs/999999")
    assert missing.status_code == 404
    assert missing.json()["code"] == "ENTITY_NOT_FOUND"

    invalid = client.get("/api/v1/livreurs/0")
    assert invalid.status_code == 422
    assert invalid.json()["code"] == "VALIDATION_ERROR"


def test_list_livreurs_pagination_sorting_and_zone_filter(client: TestClient) -> None:
    zone1 = _create_zone(client, nom="Maarif", code_postal="20100")
    zone2 = _create_zone(client, nom="Agdal", code_postal="10090")

    _create_livreur(client, nom="Zidane", email="z@smartlogi.ma", zone_id=zone1["id"])
    _create_livreur(client, nom="Alami", email="a@smartlogi.ma", zone_id=zone1["id"])
    _create_livreur(client, nom="Bennani", email="b@smartlogi.ma", zone_id=zone2["id"])

    page1 = client.get("/api/v1/livreurs?page=1&size=2&sort_by=nom&order=asc")
    assert page1.status_code == 200
    data1 = page1.json()
    assert data1["total"] == 3
    assert data1["page"] == 1
    assert data1["size"] == 2
    assert data1["total_pages"] == 2
    assert [item["nom"] for item in data1["items"]] == ["Alami", "Bennani"]

    filtered = client.get(
        f"/api/v1/livreurs?zone_id={zone1['id']}&sort_by=nom&order=asc"
    )
    assert filtered.status_code == 200
    filtered_data = filtered.json()
    assert filtered_data["total"] == 2
    assert [item["nom"] for item in filtered_data["items"]] == ["Alami", "Zidane"]


def test_list_livreurs_invalid_sort_by_returns_400(client: TestClient) -> None:
    response = client.get("/api/v1/livreurs?sort_by=inexistant")
    assert response.status_code == 400
    assert response.json()["code"] == "BUSINESS_RULE_VIOLATION"


def test_update_livreur_partial_empty_same_email_and_detach_zone(
    client: TestClient,
) -> None:
    zone = _create_zone(client, nom="Maarif", code_postal="20100")
    created = _create_livreur(
        client,
        email="karim.tazi@smartlogi.ma",
        zone_id=zone["id"],
    )
    livreur_id = created["id"]

    patched = client.patch(
        f"/api/v1/livreurs/{livreur_id}",
        json={"vehicule": "Camionnette", "email": "KARIM.NEW@SmartLogi.MA"},
    )
    assert patched.status_code == 200
    assert patched.json()["vehicule"] == "Camionnette"
    assert patched.json()["email"] == "karim.new@smartlogi.ma"
    assert patched.json()["zone_id"] == zone["id"]

    empty = client.patch(f"/api/v1/livreurs/{livreur_id}", json={})
    assert empty.status_code == 200
    assert empty.json()["vehicule"] == "Camionnette"

    same = client.patch(
        f"/api/v1/livreurs/{livreur_id}",
        json={"email": "karim.new@smartlogi.ma"},
    )
    assert same.status_code == 200
    assert same.json()["email"] == "karim.new@smartlogi.ma"

    detached = client.patch(f"/api/v1/livreurs/{livreur_id}", json={"zone_id": None})
    assert detached.status_code == 200
    assert detached.json()["zone_id"] is None


def test_update_livreur_unknown_zone_returns_404(client: TestClient) -> None:
    created = _create_livreur(client)
    livreur_id = created["id"]

    response = client.patch(f"/api/v1/livreurs/{livreur_id}", json={"zone_id": 999999})
    assert response.status_code == 404
    assert response.json()["code"] == "ENTITY_NOT_FOUND"


def test_update_livreur_null_non_nullable_field_returns_400(
    client: TestClient,
) -> None:
    created = _create_livreur(client)
    livreur_id = created["id"]

    response = client.patch(f"/api/v1/livreurs/{livreur_id}", json={"vehicule": None})
    assert response.status_code == 400
    assert response.json()["code"] == "BUSINESS_RULE_VIOLATION"


def test_update_livreur_duplicate_email_returns_409(client: TestClient) -> None:
    first = _create_livreur(client, email="first@smartlogi.ma")
    _create_livreur(client, email="second@smartlogi.ma")

    response = client.patch(
        f"/api/v1/livreurs/{first['id']}",
        json={"email": "SECOND@smartlogi.ma"},
    )
    assert response.status_code == 409
    assert response.json()["code"] == "CONFLICT"


def test_delete_livreur_and_not_found(client: TestClient) -> None:
    created = _create_livreur(client)
    livreur_id = created["id"]

    deleted = client.delete(f"/api/v1/livreurs/{livreur_id}")
    assert deleted.status_code == 204
    assert deleted.content == b""

    missing_get = client.get(f"/api/v1/livreurs/{livreur_id}")
    assert missing_get.status_code == 404
    assert missing_get.json()["code"] == "ENTITY_NOT_FOUND"

    missing_del = client.delete(f"/api/v1/livreurs/{livreur_id}")
    assert missing_del.status_code == 404
    assert missing_del.json()["code"] == "ENTITY_NOT_FOUND"


def test_list_livreurs_search_combined_with_zone(client: TestClient) -> None:
    z1 = _create_zone(client, nom="Maarif", code_postal="20100")
    z2 = _create_zone(client, nom="Agdal", code_postal="10090")
    _create_livreur(
        client,
        nom="Tazi",
        email="tazi@smartlogi.ma",
        vehicule="Moto electrique",
        zone_id=z1["id"],
    )
    _create_livreur(
        client,
        nom="Sefrioui",
        email="sef@smartlogi.ma",
        vehicule="Camionnette",
        zone_id=z1["id"],
    )
    _create_livreur(
        client,
        nom="Amrani",
        email="amr@smartlogi.ma",
        vehicule="Moto electrique",
        zone_id=z2["id"],
    )

    by_vehicule = client.get("/api/v1/livreurs?search=moto")
    assert by_vehicule.status_code == 200
    assert by_vehicule.json()["total"] == 2

    combined = client.get(f"/api/v1/livreurs?zone_id={z1['id']}&search=moto")
    assert combined.status_code == 200
    assert combined.json()["total"] == 1
    assert combined.json()["items"][0]["nom"] == "Tazi"
