from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.core import models  # noqa: F401
from app.core.config import settings
from app.core.database import Base, get_db
from app.main import app


@pytest.fixture(scope="session")
def test_engine() -> Generator[Engine, None, None]:
    """Cr?e le sch?ma sur la base *_test pour la session, puis nettoie."""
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
    """Fournit une session isol?e par transaction externe annul?e en fin de test."""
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
def client(db_session: Session) -> Generator[TestClient, None, None]:
    """Client HTTP FastAPI branch? sur la session SQLAlchemy isol?e."""

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
