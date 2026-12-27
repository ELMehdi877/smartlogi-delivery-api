from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.core import models  # noqa: F401
from app.core.config import settings
from app.core.database import Base, get_db
from app.core.security import create_access_token, hash_password
from app.main import app
from app.modules.auth.models import RoleUtilisateur, Utilisateur

TEST_ADMIN_PASSWORD = "AdminTestPassword123!"
TEST_ADMIN_PASSWORD_HASH = hash_password(TEST_ADMIN_PASSWORD)


@pytest.fixture(scope="session")
def test_engine() -> Generator[Engine, None, None]:
    """Crée le schéma sur la base *_test pour la session, puis nettoie."""
    base_url = make_url(settings.DATABASE_URL)
    test_db_name = f"{base_url.database}_test"
    if not base_url.database or not test_db_name.endswith("_test"):
        raise RuntimeError(f"Nom de base de test invalide : {test_db_name}")

    test_url = base_url.set(database=test_db_name)
    engine = create_engine(test_url, pool_pre_ping=True, echo=False)

    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    try:
        yield engine
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture
def db_session(test_engine: Engine) -> Generator[Session, None, None]:
    """Fournit une session isolée par transaction externe annulée en fin de test."""
    connection = test_engine.connect()
    transaction = connection.begin()
    session = Session(
        bind=connection,
        autoflush=False,
        join_transaction_mode="create_savepoint",
    )
    try:
        yield session
    finally:
        session.close()
        if transaction.is_active:
            transaction.rollback()
        connection.close()


@pytest.fixture
def admin_user(db_session: Session) -> Utilisateur:
    """Crée un compte GESTIONNAIRE actif dans la transaction de test."""
    admin = Utilisateur(
        email="gestionnaire.test@smartlogi.local",
        hashed_password=TEST_ADMIN_PASSWORD_HASH,
        role=RoleUtilisateur.GESTIONNAIRE,
        actif=True,
    )
    db_session.add(admin)
    db_session.flush()
    db_session.refresh(admin)
    return admin


@pytest.fixture
def admin_token(admin_user: Utilisateur) -> str:
    """Génère un JWT valide pour le GESTIONNAIRE de test."""
    return create_access_token(subject=admin_user.id, role=admin_user.role.value)


@pytest.fixture
def anon_client(db_session: Session) -> Generator[TestClient, None, None]:
    """Client HTTP non authentifié branché sur la session SQLAlchemy isolée."""

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def client(
    db_session: Session,
    admin_token: str,
) -> Generator[TestClient, None, None]:
    """Client HTTP authentifié en GESTIONNAIRE pour les tests CRUD métier."""

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(
            app,
            headers={"Authorization": f"Bearer {admin_token}"},
        ) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
