import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import psycopg2
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.db.base import Base
from app.db.session import get_db

TEST_DB_NAME = "rag_test_db"


def _admin_dsn() -> str:
    # Same server/credentials as the app DB, but targeting the maintenance
    # "postgres" database so we can create/drop the test database itself.
    base = settings.database_url.replace("postgresql+psycopg2://", "postgresql://")
    return base.rsplit("/", 1)[0] + "/postgres"


def _test_database_url() -> str:
    base = settings.database_url.rsplit("/", 1)[0]
    return f"{base}/{TEST_DB_NAME}"


@pytest.fixture(scope="session", autouse=True)
def _create_test_database():
    conn = psycopg2.connect(_admin_dsn())
    conn.autocommit = True
    with conn.cursor() as cur:
        cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (TEST_DB_NAME,))
        if cur.fetchone() is None:
            cur.execute(f'CREATE DATABASE "{TEST_DB_NAME}"')
    conn.close()
    yield


@pytest.fixture(scope="session")
def engine(_create_test_database):
    eng = create_engine(_test_database_url(), future=True)
    Base.metadata.create_all(eng)
    yield eng
    Base.metadata.drop_all(eng)
    eng.dispose()


@pytest.fixture()
def db_session(engine):
    connection = engine.connect()
    transaction = connection.begin()
    SessionLocal = sessionmaker(bind=connection, autoflush=False, autocommit=False, future=True)
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture()
def client(db_session):
    from app.main import app

    def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def admin_user(db_session):
    from app.core.security import hash_password
    from app.models.user import User, UserRole

    user = User(
        email="admin@ceibatest.com",
        full_name="Test Admin",
        hashed_password=hash_password("AdminPass123!"),
        role=UserRole.ADMIN,
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture()
def regular_user(db_session):
    from app.core.security import hash_password
    from app.models.user import User, UserRole

    user = User(
        email="user@ceibatest.com",
        full_name="Test User",
        hashed_password=hash_password("UserPass123!"),
        role=UserRole.USER,
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture()
def admin_headers(admin_user):
    from app.core.security import create_access_token

    token = create_access_token(str(admin_user.id), admin_user.role.value)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def user_headers(regular_user):
    from app.core.security import create_access_token

    token = create_access_token(str(regular_user.id), regular_user.role.value)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def stub_llm_provider(monkeypatch):
    """Replace the real LLM provider with a deterministic stub so chat tests
    don't hit Anthropic/Groq and stay fast, free, and reproducible."""
    from app.services.llm.base import LLMResponse

    class StubProvider:
        def generate(self, system_prompt, messages, model, max_tokens=4096, effort="medium"):
            return LLMResponse(
                content="Réponse de test générée par le stub.",
                model=model,
                input_tokens=42,
                output_tokens=8,
                cost_usd=0.0001,
                stop_reason="end_turn",
            )

    monkeypatch.setattr("app.services.rag_service.get_llm_provider", lambda model: StubProvider())
    return StubProvider()


@pytest.fixture()
def isolated_chroma_collection(monkeypatch):
    """Point indexing at a disposable test collection so pytest runs never
    pollute (or get polluted by) the real document collection."""
    from app.core.config import settings
    from app.services.indexing_service import _get_chroma_client

    test_collection_name = "test_documents_pytest"
    monkeypatch.setattr(settings, "chroma_collection_name", test_collection_name)
    yield test_collection_name
    try:
        _get_chroma_client().delete_collection(test_collection_name)
    except Exception:  # noqa: BLE001
        pass


@pytest.fixture()
def sync_indexing(monkeypatch):
    """Run document indexing synchronously in-process instead of enqueuing a
    Celery task — keeps document tests fast and isolated to the test DB
    transaction, without requiring a live Celery worker/broker."""
    from app.services.document_service import DocumentService

    def _run_now(self, document):
        self.run_indexing(document)

    monkeypatch.setattr(DocumentService, "enqueue_indexing", _run_now)
