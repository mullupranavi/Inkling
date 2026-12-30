"""Test setup: a fresh SQLite database per test, hash embeddings, no LLM, no scheduler."""
import os

os.environ.update({
    "DATABASE_URL": "sqlite:///./test.db",
    "ENABLE_SCHEDULER": "false",
    "EMBEDDING_PROVIDER": "hash",
    "LLM_API_KEY": "",
    "BOT_API_TOKEN": "test-bot",
    "ADMIN_TOKEN": "test-admin",
})

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import app.models  # noqa: E402,F401
from app.core.db import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(autouse=True)
def fresh_db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


@pytest.fixture
def client():
    return TestClient(app)
