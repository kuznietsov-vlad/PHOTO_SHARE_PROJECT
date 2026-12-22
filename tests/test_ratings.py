import pytest


@pytest.fixture
def photo(upload):
    return f"/api/photos/{upload()['unique_id']}"


def rate(client, photo, headers, score):
    return client.post(f"{photo}/ratings", json={"score": score}, headers=headers)


def test_average(client, headers, photo):
    for name, score in (("olena", 5), ("admin", 4), ("moderator", 4)):
        assert rate(client, photo, headers[name], score).status_code == 201
    assert client.get(photo).json()["rating"] == 4.33


def test_rating_rules(client, headers, photo):
    assert rate(client, photo, headers["vlad"], 5).status_code == 403
    assert rate(client, photo, headers["olena"], 0).status_code == 422
    assert rate(client, photo, headers["olena"], 6).status_code == 422
    assert rate(client, photo, headers["olena"], 3).status_code == 201
    assert rate(client, photo, headers["olena"], 5).status_code == 409
    assert client.get(photo).json()["rating"] == 3


def test_staff_can_see_and_delete(client, headers, photo):
    rating_id = rate(client, photo, headers["olena"], 2).json()["id"]
    url = f"/api/ratings/{rating_id}"
    assert client.get(f"{photo}/ratings", headers=headers["vlad"]).status_code == 403
    assert client.delete(url, headers=headers["olena"]).status_code == 403

    ratings = client.get(f"{photo}/ratings", headers=headers["moderator"]).json()
    assert ratings[0]["username"] == "olena"
    assert client.delete(url, headers=headers["admin"]).status_code == 204
    assert client.delete(url, headers=headers["admin"]).status_code == 404
    assert client.get(photo).json()["rating"] is None


def test_filter_and_sort_by_rating(client, headers, upload):
    good, bad, unrated = (upload(description=text)["unique_id"] for text in "abc")
    rate(client, f"/api/photos/{good}", headers["olena"], 5)
    rate(client, f"/api/photos/{bad}", headers["olena"], 2)

    def find(**params):
        items = client.get("/api/photos", params=params).json()["items"]
        return [item["unique_id"] for item in items]

    assert find(min_rating=4) == [good]
    assert find(max_rating=3) == [bad]
    assert find(sort="rating") == [good, bad, unrated]
    assert find(sort="rating", order="asc") == [bad, good, unrated]


def test_deleting_photo_removes_everything(client, headers, photo):
    rate(client, photo, headers["olena"], 5)
    client.post(f"{photo}/comments", json={"text": "Клас"}, headers=headers["olena"])
    assert client.delete(photo, headers=headers["vlad"]).status_code == 204
    assert client.delete("/api/ratings/1", headers=headers["admin"]).status_code == 404
    assert client.delete("/api/comments/1", headers=headers["admin"]).status_code == 404
