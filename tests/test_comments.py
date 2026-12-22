import pytest


@pytest.fixture
def comment(client, headers, upload):
    photo = upload()
    url = f"/api/photos/{photo['unique_id']}/comments"
    response = client.post(url, json={"text": " Гарне фото "}, headers=headers["olena"])
    assert response.status_code == 201
    return url, response.json()


def test_create_and_list(client, comment):
    url, data = comment
    assert data["text"] == "Гарне фото"
    assert data["username"] == "olena"
    assert client.get(url).json() == [data]
    assert client.get(url, params={"offset": 1}).json() == []


def test_create_errors(client, headers, comment):
    url, _ = comment
    assert client.post(url, json={"text": "   "}, headers=headers["vlad"]).status_code == 422
    assert client.post(url, json={"text": "x" * 1001}, headers=headers["vlad"]).status_code == 422
    assert client.post(url, json={"text": "Привіт"}).status_code == 401
    unknown = "/api/photos/nothing/comments"
    assert client.post(unknown, json={"text": "Привіт"}, headers=headers["vlad"]).status_code == 404


def test_only_author_can_edit(client, headers, comment):
    url = f"/api/comments/{comment[1]['id']}"
    body = {"text": "Дуже гарне фото"}
    for name in ("vlad", "moderator", "admin"):
        assert client.put(url, json=body, headers=headers[name]).status_code == 403
    response = client.put(url, json=body, headers=headers["olena"])
    assert response.json()["text"] == "Дуже гарне фото"
    assert response.json()["updated_at"] > response.json()["created_at"]


@pytest.mark.parametrize("name", ["moderator", "admin"])
def test_only_staff_can_delete(client, headers, comment, name):
    list_url, data = comment
    url = f"/api/comments/{data['id']}"
    assert client.delete(url, headers=headers["olena"]).status_code == 403
    assert client.delete(url, headers=headers[name]).status_code == 204
    assert client.get(list_url).json() == []
    assert client.delete(url, headers=headers[name]).status_code == 404
