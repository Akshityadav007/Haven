import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

os.environ.setdefault("DATABASE_URL", "sqlite://")

import app.main as main
from app.main import Base, User, app, get_db, hasher, settings


@pytest.fixture
def client(tmp_path, monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    TestingSession = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(main, "engine", engine)
    monkeypatch.setattr(main, "SessionLocal", TestingSession)
    main.login_limiter.reset()
    Base.metadata.create_all(engine)
    with TestingSession() as db:
        db.add(User(username="admin", password_hash=hasher.hash("correct horse battery staple")))
        db.commit()

    def override_db():
        with TestingSession() as db:
            yield db

    monkeypatch.setattr(settings, "storage_root", tmp_path / "storage")
    settings.storage_root.mkdir()
    app.dependency_overrides[get_db] = override_db
    test_client = TestClient(app)
    yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def signed_in(client):
    response = client.post("/api/v1/auth/login", json={"username": "admin", "password": "correct horse battery staple"})
    assert response.status_code == 200
    csrf = client.cookies.get("haven_csrf")
    client.headers.update({"X-CSRF-Token": csrf})
    return client
