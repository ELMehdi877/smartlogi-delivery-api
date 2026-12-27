from fastapi.testclient import TestClient


def _create_zone(client: TestClient, nom: str = "Maarif", code_postal: str = "20100") -> dict:
    response = client.post(
        "/api/v1/zones",
        json={"nom": nom, "code_postal": code_postal},
    )
    assert response.status_code == 201
    return response.json()


def test_create_zone_strips_whitespace(client: TestClient) -> None:
    response = client.post(
        "/api/v1/zones",
        json={"nom": "  Maarif  ", "code_postal": " 20100 "},
    )
    assert response.status_code == 201
    data = response.json()
    assert data["id"] >= 1
    assert data["nom"] == "Maarif"
    assert data["code_postal"] == "20100"
    assert data["created_at"] is not None
    assert data["updated_at"] is not None


def test_create_zone_duplicate_case_insensitive_returns_409(client: TestClient) -> None:
    _create_zone(client, nom="Maarif", code_postal="20100")

    response = client.post(
        "/api/v1/zones",
        json={"nom": "maarif", "code_postal": "20200"},
    )
    assert response.status_code == 409
    body = response.json()
    assert body["code"] == "CONFLICT"


def test_create_zone_invalid_payload_returns_422(client: TestClient) -> None:
    response = client.post(
        "/api/v1/zones",
        json={"nom": "   "},
    )
    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "VALIDATION_ERROR"
    assert body["message"] == "Données de requête invalides"
    assert isinstance(body["details"], list)


def test_get_zone_success_not_found_and_invalid_id(client: TestClient) -> None:
    created = _create_zone(client)

    ok = client.get(f"/api/v1/zones/{created["id"]}")
    assert ok.status_code == 200
    assert ok.json()["nom"] == "Maarif"

    missing = client.get("/api/v1/zones/999999")
    assert missing.status_code == 404
    assert missing.json()["code"] == "ENTITY_NOT_FOUND"

    invalid = client.get("/api/v1/zones/0")
    assert invalid.status_code == 422
    assert invalid.json()["code"] == "VALIDATION_ERROR"


def test_list_zones_pagination_and_sorting(client: TestClient) -> None:
    _create_zone(client, nom="Zouagha", code_postal="30000")
    _create_zone(client, nom="Anfa", code_postal="20000")
    _create_zone(client, nom="Maarif", code_postal="20100")

    page1 = client.get("/api/v1/zones?page=1&size=2&sort_by=nom&order=asc")
    assert page1.status_code == 200
    data1 = page1.json()
    assert data1["total"] == 3
    assert data1["page"] == 1
    assert data1["size"] == 2
    assert data1["total_pages"] == 2
    assert [item["nom"] for item in data1["items"]] == ["Anfa", "Maarif"]

    page2 = client.get("/api/v1/zones?page=2&size=2&sort_by=nom&order=asc")
    assert page2.status_code == 200
    assert [item["nom"] for item in page2.json()["items"]] == ["Zouagha"]

    desc_res = client.get("/api/v1/zones?page=1&size=2&sort_by=nom&order=desc")
    assert desc_res.status_code == 200
    assert [item["nom"] for item in desc_res.json()["items"]] == ["Zouagha", "Maarif"]


def test_list_zones_invalid_sort_by_returns_400(client: TestClient) -> None:
    response = client.get("/api/v1/zones?sort_by=inexistant")
    assert response.status_code == 400
    assert response.json()["code"] == "BUSINESS_RULE_VIOLATION"


def test_update_zone_partial_empty_and_same_name(client: TestClient) -> None:
    created = _create_zone(client, nom="Maarif", code_postal="20100")
    zone_id = created["id"]

    patched = client.patch(f"/api/v1/zones/{zone_id}", json={"code_postal": "20200"})
    assert patched.status_code == 200
    assert patched.json()["nom"] == "Maarif"
    assert patched.json()["code_postal"] == "20200"

    empty = client.patch(f"/api/v1/zones/{zone_id}", json={})
    assert empty.status_code == 200
    assert empty.json()["code_postal"] == "20200"

    same = client.patch(f"/api/v1/zones/{zone_id}", json={"nom": "Maarif"})
    assert same.status_code == 200
    assert same.json()["nom"] == "Maarif"


def test_update_zone_null_field_returns_400(client: TestClient) -> None:
    created = _create_zone(client)

    response = client.patch(f"/api/v1/zones/{created["id"]}", json={"nom": None})
    assert response.status_code == 400
    assert response.json()["code"] == "BUSINESS_RULE_VIOLATION"


def test_update_zone_duplicate_name_returns_409(client: TestClient) -> None:
    anfa = _create_zone(client, nom="Anfa", code_postal="20000")
    _create_zone(client, nom="Maarif", code_postal="20100")

    response = client.patch(f"/api/v1/zones/{anfa["id"]}", json={"nom": "maarif"})
    assert response.status_code == 409
    assert response.json()["code"] == "CONFLICT"


def test_delete_zone_and_not_found(client: TestClient) -> None:
    created = _create_zone(client)
    zone_id = created["id"]

    deleted = client.delete(f"/api/v1/zones/{zone_id}")
    assert deleted.status_code == 204
    assert deleted.content == b""

    missing_get = client.get(f"/api/v1/zones/{zone_id}")
    assert missing_get.status_code == 404
    assert missing_get.json()["code"] == "ENTITY_NOT_FOUND"

    missing_del = client.delete(f"/api/v1/zones/{zone_id}")
    assert missing_del.status_code == 404
    assert missing_del.json()["code"] == "ENTITY_NOT_FOUND"


def test_list_zones_search_and_wildcard_escape(client: TestClient) -> None:
    _create_zone(client, nom="Maarif Centre", code_postal="20100")
    _create_zone(client, nom="Agdal_Nord", code_postal="10090")

    by_name = client.get("/api/v1/zones?search=maarif")
    assert by_name.status_code == 200
    assert by_name.json()["total"] == 1
    assert by_name.json()["items"][0]["code_postal"] == "20100"

    by_cp = client.get("/api/v1/zones?search=10090")
    assert by_cp.status_code == 200
    assert by_cp.json()["total"] == 1

    wildcard = client.get("/api/v1/zones?search=Agdal_N")
    assert wildcard.status_code == 200
    assert wildcard.json()["total"] == 1
    assert client.get("/api/v1/zones?search=%25").json()["total"] == 0
    assert client.get("/api/v1/zones?search=   ").json()["total"] == 2
