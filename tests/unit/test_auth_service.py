from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from sqlalchemy.exc import IntegrityError

from app.core.exceptions import (
    ConflictError,
    EntityNotFoundError,
    UnauthorizedError,
)
from app.core.security import decode_access_token, hash_password, verify_password
from app.modules.auth.models import RoleUtilisateur, Utilisateur
from app.modules.auth.schemas import (
    LoginRequest,
    RegisterClientRequest,
    RegisterLivreurRequest,
)
from app.modules.auth.service import AuthService

PREHASHED_PASS = hash_password("Password123!")


def _make_auth_service() -> tuple[AuthService, MagicMock]:
    db = MagicMock()
    service = AuthService(db)
    service.repo = MagicMock()
    service.client_repo = MagicMock()
    service.livreur_repo = MagicMock()
    service.zone_repo = MagicMock()
    return service, db


def _pg_integrity_error(pgcode: str) -> IntegrityError:
    orig = SimpleNamespace(pgcode=pgcode)
    return IntegrityError("stmt", {}, orig)  # type: ignore[arg-type]


def test_register_client_creates_client_and_user_atomically() -> None:
    service, db = _make_auth_service()
    service.repo.get_by_email.return_value = None
    service.client_repo.get_by_email.return_value = None

    def fake_create_client(client_obj: object) -> object:
        setattr(client_obj, "id", 10)
        return client_obj

    def fake_create_user(user_obj: Utilisateur) -> Utilisateur:
        user_obj.id = 25
        user_obj.created_at = datetime.now(UTC)
        user_obj.updated_at = datetime.now(UTC)
        return user_obj

    service.client_repo.create.side_effect = fake_create_client
    service.repo.create.side_effect = fake_create_user

    user = service.register_client(
        RegisterClientRequest(
            nom="Alami",
            prenom="Youssef",
            email="Youssef@SmartLogi.ma",
            telephone="0612345678",
            adresse="Casablanca",
            password="Password123!",
        )
    )

    assert user.id == 25
    assert user.role == RoleUtilisateur.CLIENT_EXPEDITEUR
    assert user.client_id == 10
    assert verify_password("Password123!", user.hashed_password)
    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(user)


def test_register_client_duplicate_email_or_integrity_error_raises_409() -> None:
    service, db = _make_auth_service()
    service.repo.get_by_email.return_value = MagicMock()

    payload = RegisterClientRequest(
        nom="Alami",
        prenom="Youssef",
        email="dup@smartlogi.ma",
        telephone="0612345678",
        adresse="Casablanca",
        password="Password123!",
    )
    with pytest.raises(ConflictError):
        service.register_client(payload)

    service.repo.get_by_email.return_value = None
    service.client_repo.get_by_email.return_value = None
    service.client_repo.create.side_effect = _pg_integrity_error("23505")

    with pytest.raises(ConflictError):
        service.register_client(payload)
    db.rollback.assert_called_once()


def test_register_livreur_validates_zone_and_creates_account() -> None:
    service, db = _make_auth_service()
    service.repo.get_by_email.return_value = None
    service.livreur_repo.get_by_email.return_value = None
    service.zone_repo.get_by_id.return_value = None

    payload = RegisterLivreurRequest(
        nom="Tazi",
        prenom="Karim",
        email="karim@smartlogi.ma",
        telephone="0611223344",
        adresse="Casablanca",
        vehicule="Moto",
        zone_id=99,
        password="Password123!",
    )
    with pytest.raises(EntityNotFoundError):
        service.register_livreur(payload)

    service.zone_repo.get_by_id.return_value = SimpleNamespace(id=99)

    def fake_create_livreur(livreur_obj: object) -> object:
        setattr(livreur_obj, "id", 4)
        return livreur_obj

    def fake_create_user(user_obj: Utilisateur) -> Utilisateur:
        user_obj.id = 30
        return user_obj

    service.livreur_repo.create.side_effect = fake_create_livreur
    service.repo.create.side_effect = fake_create_user

    user = service.register_livreur(payload)
    assert user.id == 30
    assert user.role == RoleUtilisateur.LIVREUR
    assert user.livreur_id == 4
    db.commit.assert_called_once()


def test_register_livreur_duplicate_and_integrity_errors() -> None:
    service, db = _make_auth_service()
    payload = RegisterLivreurRequest(
        nom="Tazi",
        prenom="Karim",
        email="karim@smartlogi.ma",
        telephone="0611223344",
        adresse="Casablanca",
        vehicule="Moto",
        zone_id=1,
        password="Password123!",
    )
    service.repo.get_by_email.return_value = None
    service.livreur_repo.get_by_email.return_value = MagicMock()
    with pytest.raises(ConflictError):
        service.register_livreur(payload)

    service.livreur_repo.get_by_email.return_value = None
    service.zone_repo.get_by_id.return_value = SimpleNamespace(id=1)
    service.livreur_repo.create.side_effect = _pg_integrity_error("23505")
    with pytest.raises(ConflictError):
        service.register_livreur(payload)

    service.livreur_repo.create.side_effect = _pg_integrity_error("23503")
    with pytest.raises(EntityNotFoundError):
        service.register_livreur(payload)
    assert db.rollback.call_count == 2


def test_authenticate_success_invalid_credentials_and_inactive_user() -> None:
    service, _ = _make_auth_service()
    active_user = Utilisateur(
        id=8,
        email="client@smartlogi.ma",
        hashed_password=PREHASHED_PASS,
        role=RoleUtilisateur.CLIENT_EXPEDITEUR,
        actif=True,
        client_id=2,
    )
    service.repo.get_by_email.return_value = active_user

    token_resp = service.authenticate(
        LoginRequest(email="Client@SmartLogi.ma", password="Password123!")
    )
    claims = decode_access_token(token_resp.access_token)
    assert token_resp.token_type == "bearer"
    assert claims["sub"] == "8"
    assert claims["role"] == "CLIENT_EXPEDITEUR"

    with pytest.raises(UnauthorizedError):
        service.authenticate(
            LoginRequest(email="client@smartlogi.ma", password="WrongPassword!")
        )

    active_user.actif = False
    with pytest.raises(UnauthorizedError) as exc_inactive:
        service.authenticate(
            LoginRequest(email="client@smartlogi.ma", password="Password123!")
        )
    assert "désactivé" in exc_inactive.value.message

    service.repo.get_by_email.return_value = None
    with pytest.raises(UnauthorizedError):
        service.authenticate(
            LoginRequest(email="unknown@smartlogi.ma", password="Password123!")
        )


def test_get_active_user_by_id_and_ensure_initial_admin() -> None:
    service, db = _make_auth_service()
    service.repo.get_by_id.return_value = None
    with pytest.raises(UnauthorizedError):
        service.get_active_user_by_id(999)

    inactive = Utilisateur(
        id=2,
        email="off@smartlogi.ma",
        hashed_password=PREHASHED_PASS,
        role=RoleUtilisateur.LIVREUR,
        actif=False,
    )
    service.repo.get_by_id.return_value = inactive
    with pytest.raises(UnauthorizedError):
        service.get_active_user_by_id(2)

    inactive.actif = True
    assert service.get_active_user_by_id(2) is inactive

    assert service.ensure_initial_admin("", "short") is None
    service.repo.exists_by_role.return_value = True
    assert service.ensure_initial_admin("admin@smartlogi.ma", "AdminPass123!") is None

    service.repo.exists_by_role.return_value = False
    service.repo.get_by_email.return_value = MagicMock()
    assert service.ensure_initial_admin("admin@smartlogi.ma", "AdminPass123!") is None

    service.repo.get_by_email.return_value = None
    service.repo.create.side_effect = lambda u: setattr(u, "id", 1) or u
    created = service.ensure_initial_admin("Admin@SmartLogi.ma", "AdminPass123!")
    assert created is not None
    assert created.role == RoleUtilisateur.GESTIONNAIRE
    assert created.email == "admin@smartlogi.ma"
    db.commit.assert_called_once()
