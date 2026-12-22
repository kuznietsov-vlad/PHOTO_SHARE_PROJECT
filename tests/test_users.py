import pytest
from sqlalchemy.exc import IntegrityError

from src.repository import users as repo_users


def user_id(client, headers, name):
    return client.get("/api/users/me", headers=headers[name]).json()["id"]


def test_update_profile(client, headers):
    body = {"username": "vlad2", "bio": "Фото з подорожей"}
    response = client.put("/api/users/me", json=body, headers=headers["vlad"])
    assert response.status_code == 200
    assert response.json()["bio"] == "Фото з подорожей"
    profile = client.get("/api/users/profile/vlad2").json()
    assert profile["photos_count"] == 0
    assert "email" not in profile


@pytest.mark.parametrize(
    "body",
    [{"username": None}, {"username": "a/b"}, {"avatar_url": "javascript:alert(1)"}],
)
def test_update_profile_bad_data(client, headers, body):
    response = client.put("/api/users/me", json=body, headers=headers["vlad"])
    assert response.status_code == 422


def test_username_taken(client, headers, monkeypatch):
    body = {"username": "olena"}
    assert client.put("/api/users/me", json=body, headers=headers["vlad"]).status_code == 409

    def fail(*args):
        raise IntegrityError("update", {}, Exception())

    monkeypatch.setattr(repo_users, "update_user_profile", fail)
    body = {"username": "free_name"}
    assert client.put("/api/users/me", json=body, headers=headers["vlad"]).status_code == 409


def test_unknown_profile(client, db):
    assert client.get("/api/users/profile/nobody").status_code == 404


def test_ban_and_unban(client, headers, login):
    url = f"/api/users/{user_id(client, headers, 'vlad')}/status"
    refresh = {"refresh_token": login("vlad")["refresh_token"]}

    assert client.patch(url, json={"is_active": False}, headers=headers["moderator"]).status_code == 403
    assert client.patch(url, json={"is_active": False}, headers=headers["admin"]).status_code == 200

    assert client.get("/api/users/me", headers=headers["vlad"]).status_code == 403
    assert client.post("/api/auth/refresh", json=refresh).status_code == 403
    data = {"username": "vlad", "password": "secret123"}
    assert client.post("/api/auth/login", data=data).status_code == 403

    client.patch(url, json={"is_active": True}, headers=headers["admin"])
    assert client.get("/api/users/me", headers=headers["vlad"]).status_code == 200


def test_change_role(client, headers):
    url = f"/api/users/{user_id(client, headers, 'vlad')}/role"
    response = client.patch(url, json={"role": "moderator"}, headers=headers["admin"])
    assert response.json()["role"] == "moderator"
    assert client.patch(url, json={"role": "king"}, headers=headers["admin"]).status_code == 422


def test_admin_cannot_hurt_himself(client, headers):
    base = f"/api/users/{user_id(client, headers, 'admin')}"
    assert client.patch(f"{base}/status", json={"is_active": False}, headers=headers["admin"]).status_code == 400
    assert client.patch(f"{base}/role", json={"role": "user"}, headers=headers["admin"]).status_code == 400


def test_admin_actions_unknown_user(client, headers):
    assert client.patch("/api/users/999/status", json={"is_active": False}, headers=headers["admin"]).status_code == 404
    assert client.patch("/api/users/999/role", json={"role": "user"}, headers=headers["admin"]).status_code == 404
