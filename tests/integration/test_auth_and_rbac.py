from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import create_access_token
from app.modules.auth.models import Utilisateur
from app.modules.auth.service import AuthService


def _register_and_login_client(
    anon_client: TestClient,
    *,
    email: str = "client.auth@smartlogi.ma",
    password: str = "ClientPass123!",
) -> tuple[dict, str]:
    reg = anon_client.post(
        "/api/v1/auth/register",
        json={
            "nom": "  Alami  ",
            "prenom": "  Nadia ",
            "email": f"  {email.upper()}  ",
            "telephone": "0612345678",
            "adresse": "Casablanca",
            "password": password,
        },
    )
    assert reg.status_code == 201
    user_data = reg.json()

    login = anon_client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200
    token_data = login.json()
    assert token_data["token_type"] == "bearer"
    assert token_data["expires_in"] > 0
    return user_data, token_data["access_token"]


def test_register_login_me_and_protected_route_flow(
    anon_client: TestClient,
    client: TestClient,
) -> None:
    zone_resp = client.post(
        "/api/v1/zones",
        json={"nom": "Maarif", "code_postal": "20100"},
    )
    assert zone_resp.status_code == 201

    user_data, token = _register_and_login_client(anon_client)
    assert user_data["email"] == "client.auth@smartlogi.ma"
    assert user_data["role"] == "CLIENT_EXPEDITEUR"
    assert user_data["actif"] is True
    assert user_data["client_id"] >= 1
    assert user_data["livreur_id"] is None
    assert "password" not in user_data
    assert "hashed_password" not in user_data

    headers = {"Authorization": f"Bearer {token}"}
    me = anon_client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["id"] == user_data["id"]

    zones = anon_client.get("/api/v1/zones", headers=headers)
    assert zones.status_code == 200
    assert zones.json()["total"] == 1


def test_register_duplicate_email_returns_409(
    anon_client: TestClient,
    client: TestClient,
) -> None:
    _register_and_login_client(anon_client, email="dup@smartlogi.ma")

    dup = anon_client.post(
        "/api/v1/auth/register",
        json={
            "nom": "Autre",
            "prenom": "Client",
            "email": "DUP@smartlogi.ma",
            "telephone": "0699999999",
            "adresse": "Rabat",
            "password": "ClientPass123!",
        },
    )
    assert dup.status_code == 409
    assert dup.json()["code"] == "CONFLICT"

    existing_client = client.post(
        "/api/v1/clients",
        json={
            "nom": "Bennani",
            "prenom": "Amine",
            "email": "amine@smartlogi.ma",
            "telephone": "0688888888",
            "adresse": "Fès",
        },
    )
    assert existing_client.status_code == 201

    dup_profile = anon_client.post(
        "/api/v1/auth/register",
        json={
            "nom": "Bennani",
            "prenom": "Amine",
            "email": "amine@smartlogi.ma",
            "telephone": "0688888888",
            "adresse": "Fès",
            "password": "ClientPass123!",
        },
    )
    assert dup_profile.status_code == 409


def test_login_and_me_return_401_on_invalid_expired_or_inactive_account(
    anon_client: TestClient,
    db_session: Session,
) -> None:
    user_data, valid_token = _register_and_login_client(
        anon_client,
        email="sec@smartlogi.ma",
    )

    bad_pwd = anon_client.post(
        "/api/v1/auth/login",
        json={"email": "sec@smartlogi.ma", "password": "WrongPassword!"},
    )
    assert bad_pwd.status_code == 401
    assert bad_pwd.json()["code"] == "UNAUTHORIZED"
    assert bad_pwd.headers["WWW-Authenticate"] == "Bearer"

    unknown = anon_client.post(
        "/api/v1/auth/login",
        json={"email": "inconnu@smartlogi.ma", "password": "ClientPass123!"},
    )
    assert unknown.status_code == 401

    expired = create_access_token(
        subject=user_data["id"],
        role="CLIENT_EXPEDITEUR",
        expires_delta=timedelta(seconds=-10),
    )
    for bad_header in (
        {},
        {"Authorization": "Basic abcdef"},
        {"Authorization": "Bearer malformed.jwt.token"},
        {"Authorization": f"Bearer {expired}"},
        {"Authorization": f"Bearer {valid_token}tampered"},
    ):
        resp = anon_client.get("/api/v1/auth/me", headers=bad_header)
        assert resp.status_code == 401
        assert resp.headers["WWW-Authenticate"] == "Bearer"

    db_user = db_session.get(Utilisateur, user_data["id"])
    assert db_user is not None
    db_user.actif = False
    db_session.flush()

    assert (
        anon_client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {valid_token}"},
        ).status_code
        == 401
    )
    assert (
        anon_client.post(
            "/api/v1/auth/login",
            json={"email": "sec@smartlogi.ma", "password": "ClientPass123!"},
        ).status_code
        == 401
    )


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/api/v1/auth/me"),
        ("POST", "/api/v1/auth/livreurs"),
        ("GET", "/api/v1/zones"),
        ("POST", "/api/v1/zones"),
        ("GET", "/api/v1/clients"),
        ("GET", "/api/v1/destinataires"),
        ("GET", "/api/v1/livreurs"),
        ("GET", "/api/v1/colis"),
        ("POST", "/api/v1/colis"),
        ("GET", "/api/v1/historique"),
    ],
)
def test_protected_endpoints_without_token_return_401(
    anon_client: TestClient,
    method: str,
    path: str,
) -> None:
    response = anon_client.request(method, path)
    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHORIZED"
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_rbac_403_matrix_for_client_and_livreur_roles(
    anon_client: TestClient,
    client: TestClient,
) -> None:
    zone = client.post(
        "/api/v1/zones",
        json={"nom": "Agdal", "code_postal": "10090"},
    ).json()

    _, client_token = _register_and_login_client(
        anon_client,
        email="rbac.client@smartlogi.ma",
    )
    client_headers = {"Authorization": f"Bearer {client_token}"}

    liv_reg = client.post(
        "/api/v1/auth/livreurs",
        json={
            "nom": "Tazi",
            "prenom": "Karim",
            "email": "rbac.livreur@smartlogi.ma",
            "telephone": "0611223344",
            "adresse": "Rabat",
            "vehicule": "Moto",
            "zone_id": zone["id"],
            "password": "LivreurPass123!",
        },
    )
    assert liv_reg.status_code == 201
    liv_token = anon_client.post(
        "/api/v1/auth/login",
        json={
            "email": "rbac.livreur@smartlogi.ma",
            "password": "LivreurPass123!",
        },
    ).json()["access_token"]
    livreur_headers = {"Authorization": f"Bearer {liv_token}"}

    dest = anon_client.post(
        "/api/v1/destinataires",
        json={
            "nom": "Dest",
            "prenom": "Test",
            "email": "dest.rbac@smartlogi.ma",
            "telephone": "0677777777",
            "adresse": "Rabat",
        },
        headers=client_headers,
    )
    assert dest.status_code == 201
    dest_id = dest.json()["id"]

    colis = anon_client.post(
        "/api/v1/colis",
        json={
            "description": "Colis RBAC",
            "poids": 1.5,
            "priorite": "NORMALE",
            "ville_destination": "Rabat",
            "destinataire_id": dest_id,
            "zone_id": zone["id"],
        },
        headers=client_headers,
    )
    assert colis.status_code == 201
    colis_id = colis.json()["id"]

    for method, url, payload in (
        ("POST", "/api/v1/zones", {"nom": "X", "code_postal": "10000"}),
        ("PATCH", f"/api/v1/zones/{zone['id']}", {"nom": "Y"}),
        ("DELETE", f"/api/v1/zones/{zone['id']}", None),
        ("PATCH", f"/api/v1/destinataires/{dest_id}", {"adresse": "Casa"}),
        ("DELETE", f"/api/v1/destinataires/{dest_id}", None),
        ("GET", "/api/v1/clients", None),
        ("GET", "/api/v1/livreurs", None),
        ("GET", "/api/v1/historique", None),
        (
            "POST",
            "/api/v1/auth/livreurs",
            {
                "nom": "A",
                "prenom": "B",
                "email": "x@smartlogi.ma",
                "telephone": "0600",
                "adresse": "Rabat",
                "vehicule": "Moto",
                "password": "Password123!",
            },
        ),
        ("PATCH", f"/api/v1/colis/{colis_id}", {"priorite": "HAUTE"}),
        ("PATCH", f"/api/v1/colis/{colis_id}/statut", {"statut": "COLLECTE"}),
        (
            "PATCH",
            f"/api/v1/colis/{colis_id}/assigner",
            {"livreur_id": liv_reg.json()["livreur_id"]},
        ),
        ("DELETE", f"/api/v1/colis/{colis_id}", None),
    ):
        resp = anon_client.request(method, url, json=payload, headers=client_headers)
        assert resp.status_code == 403, f"Attendu 403 pour client sur {method} {url}"
        assert resp.json()["code"] == "FORBIDDEN"

    for method, url, payload in (
        ("GET", "/api/v1/zones", None),
        ("GET", "/api/v1/clients", None),
        ("GET", "/api/v1/destinataires", None),
        ("POST", "/api/v1/destinataires", None),
        ("GET", "/api/v1/livreurs", None),
        ("GET", "/api/v1/historique", None),
        (
            "POST",
            "/api/v1/colis",
            {
                "description": "Interdit livreur",
                "poids": 1.0,
                "priorite": "NORMALE",
                "ville_destination": "Rabat",
                "destinataire_id": dest_id,
                "zone_id": zone["id"],
            },
        ),
        ("PATCH", f"/api/v1/colis/{colis_id}", {"priorite": "HAUTE"}),
        (
            "PATCH",
            f"/api/v1/colis/{colis_id}/assigner",
            {"livreur_id": liv_reg.json()["livreur_id"]},
        ),
        ("DELETE", f"/api/v1/colis/{colis_id}", None),
    ):
        resp = anon_client.request(method, url, json=payload, headers=livreur_headers)
        assert resp.status_code == 403, f"Attendu 403 pour livreur sur {method} {url}"


def test_initial_admin_bootstrap_idempotence(db_session: Session) -> None:
    service = AuthService(db_session)
    first = service.ensure_initial_admin("first.admin@smartlogi.ma", "AdminPass123!")
    assert first is not None
    assert first.role.value == "GESTIONNAIRE"
    assert (
        service.ensure_initial_admin("second.admin@smartlogi.ma", "AdminPass123!")
        is None
    )
