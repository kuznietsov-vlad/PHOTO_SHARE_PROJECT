import os

# змінні потрібні до імпорту src, інакше Settings не створиться
os.environ["DATABASE_URL"] = os.getenv("TEST_DATABASE_URL", "sqlite://")
os.environ["SECRET_KEY"] = "test-secret-key-only-for-tests-1234567890"
os.environ["CLOUDINARY_NAME"] = "test"
os.environ["CLOUDINARY_API_KEY"] = "test"
os.environ["CLOUDINARY_API_SECRET"] = "test"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.database.db import Base, get_db
from src.database.models import RoleEnum, User
from src.main import app

DB_URL = os.environ["DATABASE_URL"]

if DB_URL.startswith("sqlite"):
    engine = create_engine(
        DB_URL, connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
else:
    engine = create_engine(DB_URL)

TestSession = sessionmaker(bind=engine, autoflush=False)


@pytest.fixture
def db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    session = TestSession()
    yield session
    session.close()


@pytest.fixture
def client(db):
    def override_get_db():
        session = TestSession()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def signup(client):
    def _signup(username, password="secret123"):
        return client.post(
            "/api/auth/signup",
            json={
                "username": username,
                "email": f"{username}@example.com",
                "password": password,
            },
        )

    return _signup


@pytest.fixture
def login(client):
    def _login(username, password="secret123"):
        return client.post(
            "/api/auth/login", data={"username": username, "password": password}
        ).json()

    return _login


@pytest.fixture
def headers(db, signup, login):
    """Заголовки з токенами: admin, moderator і двоє звичайних користувачів."""
    result = {}
    for username in ("admin", "moderator", "vlad", "olena"):
        assert signup(username).status_code == 201
        if username == "moderator":
            db.query(User).filter_by(username=username).update(
                {"role": RoleEnum.moderator}
            )
            db.commit()
        token = login(username)["access_token"]
        result[username] = {"Authorization": f"Bearer {token}"}
    return result
