from datetime import timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, OperationalError

from src.database.db import get_db
from src.database.models import BlacklistedToken
from src.main import app
from src.repository import users as repo_users
from src.services.auth import auth_service


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def test_first_user_is_admin(signup):
    assert signup("first").json()["role"] == "admin"
    assert signup("second").json()["role"] == "user"


def test_signup_duplicates(client, signup):
    signup("vlad")
    assert signup("vlad").status_code == 409
    same_email = {"username": "other", "email": "VLAD@example.com", "password": "secret123"}
    assert client.post("/api/auth/signup", json=same_email).status_code == 409


def test_signup_race_returns_409(signup, monkeypatch):
    def fail(*args):
        raise IntegrityError("insert", {}, Exception())

    monkeypatch.setattr(repo_users, "create_user", fail)
    assert signup("vlad").status_code == 409


@pytest.mark.parametrize("username", ["ab", "a/b/c", "vlad@mail", "з пробілом"])
def test_signup_bad_username(client, username):
    body = {"username": username, "email": "a@example.com", "password": "secret123"}
    assert client.post("/api/auth/signup", json=body).status_code == 422


def test_password_limit_is_in_bytes(signup, login):
    assert signup("short", "п" * 36).status_code == 201
    assert "access_token" in login("short", "п" * 36)
    assert signup("long", "п" * 37).status_code == 422


def test_login(client, signup, login):
    signup("vlad")
    assert "access_token" in login("vlad")
    assert "access_token" in login("VLAD@example.com")
    for name, password in (("vlad", "wrong"), ("nobody", "secret123"), ("vlad", "п" * 50)):
        data = {"username": name, "password": password}
        assert client.post("/api/auth/login", data=data).status_code == 401


def test_two_logins_give_different_tokens(signup, login):
    signup("vlad")
    assert login("vlad")["access_token"] != login("vlad")["access_token"]


def test_refresh_token_works_once(client, signup, login):
    signup("vlad")
    body = {"refresh_token": login("vlad")["refresh_token"]}
    first = client.post("/api/auth/refresh", json=body)
    assert first.status_code == 200
    assert client.post("/api/auth/refresh", json=body).status_code == 401
    new = {"refresh_token": first.json()["refresh_token"]}
    assert client.post("/api/auth/refresh", json=new).status_code == 200


def test_refresh_rejects_wrong_tokens(client, signup, login):
    signup("vlad")
    access = login("vlad")["access_token"]
    no_sub = auth_service.create_refresh_token({})
    unknown = auth_service.create_refresh_token({"sub": "ghost@example.com"})
    for token in (access, no_sub, unknown, "abc"):
        response = client.post("/api/auth/refresh", json={"refresh_token": token})
        assert response.status_code == 401


def test_logout_blocks_both_tokens(client, signup, login):
    signup("vlad")
    tokens = login("vlad")
    auth = bearer(tokens["access_token"])
    refresh = {"refresh_token": tokens["refresh_token"]}
    assert client.post("/api/auth/logout", json=refresh, headers=auth).status_code == 200
    assert client.get("/api/users/me", headers=auth).status_code == 401
    assert client.post("/api/auth/refresh", json=refresh).status_code == 401


def test_logout_without_body(client, signup, login):
    signup("vlad")
    auth = bearer(login("vlad")["access_token"])
    assert client.post("/api/auth/logout", headers=auth).status_code == 200
    assert client.get("/api/users/me", headers=auth).status_code == 401


def test_logout_with_foreign_refresh(client, signup, login):
    signup("vlad")
    signup("olena")
    auth = bearer(login("vlad")["access_token"])
    foreign = {"refresh_token": login("olena")["refresh_token"]}
    assert client.post("/api/auth/logout", json=foreign, headers=auth).status_code == 403
    assert client.post("/api/auth/refresh", json=foreign).status_code == 200


def test_blacklist_keeps_hash_and_drops_expired(db):
    past = auth_service.create_access_token({"sub": "a"}, timedelta(minutes=5))
    expires_at = auth_service.get_expiration(past)
    repo_users.add_token_to_blacklist("old", expires_at - timedelta(days=1), db)
    repo_users.add_token_to_blacklist(past, expires_at, db)
    saved = db.scalars(select(BlacklistedToken.token)).all()
    assert len(saved) == 1
    assert saved[0] != past


def test_bad_access_tokens(client, signup, login):
    signup("vlad")
    tokens = [
        login("vlad")["refresh_token"],
        auth_service.create_access_token({}),
        auth_service.create_access_token({"sub": "ghost@example.com"}),
        auth_service.create_access_token({"sub": "vlad@example.com"}, timedelta(seconds=-1)),
    ]
    for token in tokens:
        assert client.get("/api/users/me", headers=bearer(token)).status_code == 401


def test_healthchecker(client):
    assert client.get("/api/healthchecker").status_code == 200


def test_healthchecker_without_db(client):
    class BrokenSession:
        def execute(self, *args):
            raise OperationalError("SELECT 1", {}, Exception("password=secret"))

    app.dependency_overrides[get_db] = lambda: BrokenSession()
    response = client.get("/api/healthchecker")
    assert response.status_code == 503
    assert "secret" not in response.text
