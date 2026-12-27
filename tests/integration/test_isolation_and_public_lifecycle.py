from fastapi.testclient import TestClient


def _register_client(
    anon_client: TestClient,
    email: str,
    nom: str = "Client",
) -> tuple[dict, dict[str, str]]:
    reg = anon_client.post(
        "/api/v1/auth/register",
        json={
            "nom": nom,
            "prenom": "Test",
            "email": email,
            "telephone": "0600000001",
            "adresse": "Casablanca",
            "password": "Password123!",
        },
    )
    assert reg.status_code == 201
    tok = anon_client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Password123!"},
    ).json()["access_token"]
    return reg.json(), {"Authorization": f"Bearer {tok}"}


def _register_livreur(
    admin_client: TestClient,
    anon_client: TestClient,
    email: str,
    zone_id: int,
) -> tuple[dict, dict[str, str]]:
    reg = admin_client.post(
        "/api/v1/auth/livreurs",
        json={
            "nom": "Livreur",
            "prenom": "Test",
            "email": email,
            "telephone": "0611111111",
            "adresse": "Casablanca",
            "vehicule": "Fourgon",
            "zone_id": zone_id,
            "password": "Password123!",
        },
    )
    assert reg.status_code == 201
    tok = anon_client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Password123!"},
    ).json()["access_token"]
    return reg.json(), {"Authorization": f"Bearer {tok}"}


def test_data_isolation_between_clients_and_between_livreurs(
    anon_client: TestClient,
    client: TestClient,
) -> None:
    zone = client.post(
        "/api/v1/zones",
        json={"nom": "Anfa", "code_postal": "20050"},
    ).json()

    user_a, headers_a = _register_client(anon_client, "client.a@smartlogi.ma", "ClientA")
    user_b, headers_b = _register_client(anon_client, "client.b@smartlogi.ma", "ClientB")

    liv_1, headers_l1 = _register_livreur(
        client,
        anon_client,
        "liv1@smartlogi.ma",
        zone["id"],
    )
    liv_2, headers_l2 = _register_livreur(
        client,
        anon_client,
        "liv2@smartlogi.ma",
        zone["id"],
    )

    dest = anon_client.post(
        "/api/v1/destinataires",
        json={
            "nom": "Bennani",
            "prenom": "Sara",
            "email": "sara.iso@smartlogi.ma",
            "telephone": "0622222222",
            "adresse": "Casablanca",
        },
        headers=headers_a,
    ).json()

    impersonate = anon_client.post(
        "/api/v1/colis",
        json={
            "description": "Tentative usurpation",
            "poids": 1.0,
            "priorite": "NORMALE",
            "ville_destination": "Casablanca",
            "client_id": user_b["client_id"],
            "destinataire_id": dest["id"],
            "zone_id": zone["id"],
        },
        headers=headers_a,
    )
    assert impersonate.status_code == 403

    force_livreur = anon_client.post(
        "/api/v1/colis",
        json={
            "description": "Tentative assignation directe",
            "poids": 1.0,
            "priorite": "NORMALE",
            "ville_destination": "Casablanca",
            "destinataire_id": dest["id"],
            "zone_id": zone["id"],
            "livreur_id": liv_1["livreur_id"],
        },
        headers=headers_a,
    )
    assert force_livreur.status_code == 403

    colis_a = anon_client.post(
        "/api/v1/colis",
        json={
            "description": "Colis de A",
            "poids": 2.0,
            "priorite": "HAUTE",
            "ville_destination": "Casablanca",
            "destinataire_id": dest["id"],
            "zone_id": zone["id"],
        },
        headers=headers_a,
    ).json()

    colis_b = anon_client.post(
        "/api/v1/colis",
        json={
            "description": "Colis de B",
            "poids": 4.0,
            "priorite": "NORMALE",
            "ville_destination": "Casablanca",
            "destinataire_id": dest["id"],
            "zone_id": zone["id"],
        },
        headers=headers_b,
    ).json()

    list_a = anon_client.get("/api/v1/colis", headers=headers_a)
    assert list_a.status_code == 200
    assert [item["id"] for item in list_a.json()["items"]] == [colis_a["id"]]

    assert (
        anon_client.get(
            f"/api/v1/colis?client_id={user_b['client_id']}",
            headers=headers_a,
        ).status_code
        == 403
    )
    assert (
        anon_client.get(f"/api/v1/colis/{colis_b['id']}", headers=headers_a).status_code
        == 403
    )
    assert (
        anon_client.get(
            f"/api/v1/colis/{colis_b['id']}/suivi",
            headers=headers_a,
        ).status_code
        == 403
    )
    assert (
        anon_client.get(
            f"/api/v1/colis/{colis_b['id']}/historique",
            headers=headers_a,
        ).status_code
        == 403
    )

    assert (
        client.patch(
            f"/api/v1/colis/{colis_a['id']}/assigner",
            json={"livreur_id": liv_1["livreur_id"]},
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/colis/{colis_b['id']}/assigner",
            json={"livreur_id": liv_2["livreur_id"]},
        ).status_code
        == 200
    )

    list_l1 = anon_client.get("/api/v1/colis", headers=headers_l1)
    assert list_l1.status_code == 200
    assert [item["id"] for item in list_l1.json()["items"]] == [colis_a["id"]]

    assert (
        anon_client.get(
            f"/api/v1/colis?livreur_id={liv_2['livreur_id']}",
            headers=headers_l1,
        ).status_code
        == 403
    )
    assert (
        anon_client.get(f"/api/v1/colis/{colis_b['id']}", headers=headers_l1).status_code
        == 403
    )
    assert (
        anon_client.patch(
            f"/api/v1/colis/{colis_b['id']}/statut",
            json={"statut": "COLLECTE"},
            headers=headers_l1,
        ).status_code
        == 403
    )


def test_full_multi_role_parcel_lifecycle_and_public_tracking(
    anon_client: TestClient,
    client: TestClient,
) -> None:
    health = anon_client.get("/health")
    assert health.status_code == 200
    assert health.headers["X-Content-Type-Options"] == "nosniff"
    assert health.headers["X-Frame-Options"] == "DENY"

    zone = client.post(
        "/api/v1/zones",
        json={"nom": "Gueliz", "code_postal": "40000"},
    ).json()
    liv, headers_liv = _register_livreur(
        client,
        anon_client,
        "liv.cycle@smartlogi.ma",
        zone["id"],
    )
    _, headers_cli = _register_client(
        anon_client,
        "cli.cycle@smartlogi.ma",
        "ExpCycle",
    )

    dest = anon_client.post(
        "/api/v1/destinataires",
        json={
            "nom": "Idrissi",
            "prenom": "Meryem",
            "email": "meryem@smartlogi.ma",
            "telephone": "0633333333",
            "adresse": "Marrakech",
        },
        headers=headers_cli,
    ).json()

    created = anon_client.post(
        "/api/v1/colis",
        json={
            "description": "Équipement médical",
            "poids": 5.5,
            "priorite": "URGENTE",
            "ville_destination": "Marrakech",
            "destinataire_id": dest["id"],
            "zone_id": zone["id"],
        },
        headers=headers_cli,
    )
    assert created.status_code == 201
    colis_id = created.json()["id"]

    pub_initial = anon_client.get(f"/api/v1/public/colis/{colis_id}/statut")
    assert pub_initial.status_code == 200
    pub_body = pub_initial.json()
    assert set(pub_body.keys()) == {"statut", "updated_at", "ville_destination"}
    assert pub_body["statut"] == "CREE"
    assert pub_body["ville_destination"] == "Marrakech"

    assert anon_client.get("/api/v1/public/colis/999999/statut").status_code == 404

    assigned = client.patch(
        f"/api/v1/colis/{colis_id}/assigner",
        json={"livreur_id": liv["livreur_id"]},
    )
    assert assigned.status_code == 200

    for next_statut in ("COLLECTE", "EN_STOCK", "EN_TRANSIT", "LIVRE"):
        step_resp = anon_client.patch(
            f"/api/v1/colis/{colis_id}/statut",
            json={"statut": next_statut, "commentaire": f"Étape {next_statut}"},
            headers=headers_liv,
        )
        assert step_resp.status_code == 200
        assert step_resp.json()["statut"] == next_statut

    pub_final = anon_client.get(f"/api/v1/public/colis/{colis_id}/statut")
    assert pub_final.status_code == 200
    assert pub_final.json()["statut"] == "LIVRE"

    hist = anon_client.get(
        f"/api/v1/colis/{colis_id}/historique?page=1&size=10&order=asc",
        headers=headers_cli,
    )
    assert hist.status_code == 200
    statuts = [entry["statut_colis"] for entry in hist.json()["items"]]
    assert statuts == ["CREE", "COLLECTE", "EN_STOCK", "EN_TRANSIT", "LIVRE"]
