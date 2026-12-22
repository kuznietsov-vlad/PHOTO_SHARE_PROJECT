import io
from datetime import datetime, timedelta, timezone

import pytest
from cloudinary.exceptions import Error as CloudinaryError
from PIL import Image
from sqlalchemy.exc import OperationalError

from src.database.models import Photo, Tag
from src.repository import photos as repo_photos
from src.services import images


def test_upload(upload, storage, client):
    photo = upload(tags="#Море, море, , Літо")
    assert photo["tags"] == ["літо", "море"]
    assert photo["username"] == "vlad"
    assert photo["rating"] is None
    assert len(storage) == 1
    assert client.get(f"/api/photos/{photo['unique_id']}").json() == photo
    assert client.get("/api/users/profile/vlad").json()["photos_count"] == 1


def test_tags_are_shared(upload, db):
    upload(tags="море")
    upload("olena", tags="море, гори")
    assert db.query(Tag).count() == 2


@pytest.mark.parametrize("tags", ["a,b,c,d,e,f", "x" * 51])
def test_upload_bad_tags(client, headers, storage, make_image, tags):
    files = {"file": ("a.jpg", make_image())}
    response = client.post("/api/photos", files=files, data={"tags": tags}, headers=headers["vlad"])
    assert response.status_code == 422
    assert storage == []


@pytest.mark.parametrize("image_format, code", [("PNG", 201), ("WEBP", 201), ("GIF", 415)])
def test_upload_formats(client, headers, storage, make_image, image_format, code):
    files = {"file": ("a.jpg", make_image(image_format), "image/jpeg")}
    assert client.post("/api/photos", files=files, headers=headers["vlad"]).status_code == code


def test_upload_not_image(client, headers, storage):
    files = {"file": ("a.jpg", b"<script>", "image/jpeg")}
    assert client.post("/api/photos", files=files, headers=headers["vlad"]).status_code == 415


def test_upload_too_big(client, headers, storage, make_image, monkeypatch):
    monkeypatch.setattr(images, "MAX_FILE_SIZE", 10)
    files = {"file": ("a.jpg", make_image())}
    assert client.post("/api/photos", files=files, headers=headers["vlad"]).status_code == 413


def test_upload_needs_login(client, db, make_image):
    assert client.post("/api/photos", files={"file": ("a.jpg", make_image())}).status_code == 401


def test_storage_not_configured(client, headers, make_image, monkeypatch):
    monkeypatch.setattr(images.settings, "cloudinary_api_key", "")
    files = {"file": ("a.jpg", make_image())}
    assert client.post("/api/photos", files=files, headers=headers["vlad"]).status_code == 503


def test_storage_errors(client, headers, upload, make_image, monkeypatch):
    photo = upload()

    def fail(*args, **kwargs):
        raise CloudinaryError("api_secret")

    monkeypatch.setattr(images.cloudinary.uploader, "upload", fail)
    monkeypatch.setattr(images.cloudinary.uploader, "destroy", fail)
    files = {"file": ("a.jpg", make_image())}
    response = client.post("/api/photos", files=files, headers=headers["vlad"])
    assert response.status_code == 502
    assert "api_secret" not in response.text

    url = f"/api/photos/{photo['unique_id']}"
    assert client.delete(url, headers=headers["vlad"]).status_code == 502
    assert client.get(url).status_code == 200


def test_file_removed_if_db_fails(client, headers, storage, make_image, monkeypatch):
    def fail(*args):
        raise OperationalError("insert", {}, Exception())

    monkeypatch.setattr(repo_photos, "create_photo", fail)
    with pytest.raises(OperationalError):
        client.post("/api/photos", files={"file": ("a.jpg", make_image())}, headers=headers["vlad"])
    assert storage == []


def test_update(client, headers, upload):
    url = f"/api/photos/{upload()['unique_id']}"
    response = client.put(url, json={"description": "Новий опис"}, headers=headers["vlad"])
    assert response.json()["description"] == "Новий опис"
    assert response.json()["tags"] == ["літо", "море"]
    response = client.put(url, json={"tags": ["Гори"]}, headers=headers["admin"])
    assert response.json()["description"] == "Новий опис"
    assert response.json()["tags"] == ["гори"]
    assert client.put(url, json={"tags": []}, headers=headers["vlad"]).json()["tags"] == []


def test_only_owner_or_admin_can_change(client, headers, upload, storage):
    url = f"/api/photos/{upload()['unique_id']}"
    for name in ("olena", "moderator"):
        assert client.put(url, json={"description": "x"}, headers=headers[name]).status_code == 403
        assert client.delete(url, headers=headers[name]).status_code == 403
    assert client.delete(url, headers=headers["admin"]).status_code == 204
    assert client.get(url).status_code == 404
    assert storage == []


def test_search(client, headers, upload, db):
    sea = upload(description="Море 100% синє", tags="море")
    upload("olena", description="Карпати", tags="гори")
    find = lambda **params: client.get("/api/photos", params=params).json()

    assert find()["total"] == 2
    assert find(keyword="100%")["items"][0]["unique_id"] == sea["unique_id"]
    assert find(keyword="%")["total"] == 1
    assert find(tag="#ГОРИ")["total"] == 1
    assert find(tag="гор")["total"] == 0
    assert find(limit=1)["total"] == 2
    assert len(find(limit=1, offset=1)["items"]) == 1

    old = datetime.now(timezone.utc) - timedelta(days=10)
    db.query(Photo).filter_by(unique_id=sea["unique_id"]).update({"created_at": old})
    db.commit()
    day = old.date().isoformat()
    assert find(date_from=day, date_to=day)["items"][0]["unique_id"] == sea["unique_id"]
    assert find(date_to=day)["total"] == 1
    assert find(order="asc")["items"][0]["unique_id"] == sea["unique_id"]
    assert find(order="desc")["items"][1]["unique_id"] == sea["unique_id"]


def test_search_by_username(client, headers, upload):
    upload()
    upload("olena")
    params = {"username": "olena"}
    assert client.get("/api/photos", params=params).status_code == 403
    assert client.get("/api/photos", params=params, headers=headers["vlad"]).status_code == 403
    for name in ("moderator", "admin"):
        response = client.get("/api/photos", params=params, headers=headers[name])
        assert response.json()["total"] == 1


def test_transformation_and_qr(client, headers, upload):
    base = f"/api/photos/{upload()['unique_id']}/transformations"
    body = {"width": 300, "height": 300, "crop": "thumb", "gravity": "face", "effect": "sepia",
            "angle": 15, "radius": "max"}
    response = client.post(base, json=body, headers=headers["vlad"])
    assert response.status_code == 201
    url = response.json()["transformed_url"]
    for part in ("w_300", "h_300", "c_thumb", "g_face", "e_sepia", "a_15", "r_max"):
        assert part in url
    assert client.get(base).json() == [response.json()]

    qr = client.get(f"/api/transformations/{response.json()['id']}/qrcode")
    assert qr.headers["content-type"] == "image/png"
    assert Image.open(io.BytesIO(qr.content)).format == "PNG"
    assert client.get("/api/transformations/999/qrcode").status_code == 404


def test_transformation_defaults(client, headers, upload):
    base = f"/api/photos/{upload()['unique_id']}/transformations"
    url = client.post(base, json={"width": 200}, headers=headers["vlad"]).json()["transformed_url"]
    assert "c_scale" in url
    url = client.post(base, json={"effect": "blur"}, headers=headers["vlad"]).json()["transformed_url"]
    assert "e_blur:300" in url
    assert client.post(base, json={"width": 200}, headers=headers["olena"]).status_code == 403


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"width": 0},
        {"radius": 5000},
        {"crop": "fill"},
        {"width": 100, "gravity": "face"},
        {"effect": "unknown"},
        {"overlay": "text"},
    ],
)
def test_transformation_bad_params(client, headers, upload, body):
    base = f"/api/photos/{upload()['unique_id']}/transformations"
    assert client.post(base, json=body, headers=headers["vlad"]).status_code == 422
