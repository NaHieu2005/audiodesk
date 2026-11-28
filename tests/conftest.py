from datetime import date
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker
from backend import db as m
from backend.main import app, get_db
from backend.seed import seed

CLOCK = date(2026, 11, 28)


@pytest.fixture
def database(tmp_path, monkeypatch):
    monkeypatch.setenv("PROVIDER", "demo")
    monkeypatch.setattr(m, "today", lambda: CLOCK)
    engine = m.make_engine("sqlite:///" + (tmp_path / "test.db").as_posix())
    m.Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    with factory() as db:
        seed(db, CLOCK)
    yield factory
    engine.dispose()


@pytest.fixture
def client(database):
    def override():
        with database() as db:
            yield db

    app.dependency_overrides[get_db] = override
    with TestClient(app) as client:
        client.post("/api/auth/login", json={"email": "customer1@demo.local", "password": "Demo123!"})
        yield client
    app.dependency_overrides.clear()
