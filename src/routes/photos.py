import json
from datetime import date
from typing import Literal

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Response,
    UploadFile,
    status,
)
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from src.database.db import get_db
from src.database.models import Photo, RoleEnum, User
from src.repository import photos as repo_photos
from src.schemas.photos import (
    MAX_DESCRIPTION,
    PhotoListSchema,
    PhotoResponseSchema,
    PhotoUpdateSchema,
    TransformationSchema,
    TransformedPhotoSchema,
    normalize_tags,
)
from src.services import images
from src.services.auth import get_current_user, get_optional_user

router = APIRouter(prefix="/api", tags=["Photos"])


def get_photo_or_404(unique_id: str, db: Session = Depends(get_db)) -> Photo:
    photo = repo_photos.get_photo(unique_id, db)
    if photo is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Photo not found"
        )
    return photo


def get_editable_photo(
    photo: Photo = Depends(get_photo_or_404),
    current_user: User = Depends(get_current_user),
) -> Photo:
    if photo.user_id != current_user.id and current_user.role != RoleEnum.admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the owner or admin can do this",
        )
    return photo


def build_response(photo: Photo, rating: float | None) -> PhotoResponseSchema:
    return PhotoResponseSchema(
        unique_id=photo.unique_id,
        image_url=photo.image_url,
        description=photo.description,
        username=photo.user.username,
        tags=sorted(tag.name for tag in photo.tags),
        rating=None if rating is None else round(float(rating), 2),
        created_at=photo.created_at,
        updated_at=photo.updated_at,
    )


@router.post(
    "/photos",
    response_model=PhotoResponseSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Завантаження фото з описом і тегами",
)
def upload_photo(
    file: UploadFile = File(description="JPEG, PNG або WebP до 10 МБ"),
    description: str | None = Form(default=None, max_length=MAX_DESCRIPTION),
    tags: str = Form(default="", description="До 5 тегів через кому"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        tag_names = normalize_tags(tags.split(","))
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e

    content = images.read_image(file)
    image_url, public_id = images.upload_image(content)
    try:
        photo = repo_photos.create_photo(
            current_user, image_url, public_id, description, tag_names, db
        )
    except SQLAlchemyError:
        # без запису в базі файл у Cloudinary нікому не потрібен
        db.rollback()
        images.delete_image(public_id)
        raise
    return build_response(photo, None)


@router.get("/photos", response_model=PhotoListSchema, summary="Пошук і список фото")
def list_photos(
    keyword: str | None = Query(default=None, max_length=100),
    tag: str | None = Query(default=None, max_length=51),
    username: str | None = Query(
        default=None, description="Лише для moderator та admin"
    ),
    min_rating: float | None = Query(default=None, ge=1, le=5),
    max_rating: float | None = Query(default=None, ge=1, le=5),
    date_from: date | None = None,
    date_to: date | None = None,
    sort: Literal["date", "rating"] = "date",
    order: Literal["asc", "desc"] = "desc",
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    if username and (current_user is None or current_user.role == RoleEnum.user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only moderator or admin can search by username",
        )
    total, rows = repo_photos.search_photos(
        db,
        keyword=keyword,
        tag=tag.strip().lstrip("#").lower() if tag else None,
        username=username,
        min_rating=min_rating,
        max_rating=max_rating,
        date_from=date_from,
        date_to=date_to,
        sort=sort,
        order=order,
        limit=limit,
        offset=offset,
    )
    return PhotoListSchema(
        total=total, items=[build_response(photo, rating) for photo, rating in rows]
    )


@router.get(
    "/photos/{unique_id}",
    response_model=PhotoResponseSchema,
    summary="Фото за унікальним посиланням",
)
def read_photo(photo: Photo = Depends(get_photo_or_404), db: Session = Depends(get_db)):
    return build_response(photo, repo_photos.get_rating(photo, db))


@router.put(
    "/photos/{unique_id}",
    response_model=PhotoResponseSchema,
    summary="Зміна опису і тегів (власник або admin)",
)
def update_photo(
    body: PhotoUpdateSchema,
    photo: Photo = Depends(get_editable_photo),
    db: Session = Depends(get_db),
):
    photo = repo_photos.update_photo(photo, body.model_dump(exclude_unset=True), db)
    return build_response(photo, repo_photos.get_rating(photo, db))


@router.delete(
    "/photos/{unique_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Видалення фото (власник або admin)",
)
def delete_photo(
    photo: Photo = Depends(get_editable_photo), db: Session = Depends(get_db)
):
    images.delete_image(photo.public_id)
    repo_photos.delete_photo(photo, db)


@router.post(
    "/photos/{unique_id}/transformations",
    response_model=TransformedPhotoSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Створення зміненої версії фото (власник або admin)",
)
def create_transformation(
    body: TransformationSchema,
    photo: Photo = Depends(get_editable_photo),
    db: Session = Depends(get_db),
):
    params = body.model_dump(exclude_none=True)
    url = images.build_transformed_url(photo.public_id, params)
    return repo_photos.create_transformed_photo(photo, url, json.dumps(params), db)


@router.get(
    "/photos/{unique_id}/transformations",
    response_model=list[TransformedPhotoSchema],
    summary="Усі змінені версії фото",
)
def list_transformations(
    photo: Photo = Depends(get_photo_or_404), db: Session = Depends(get_db)
):
    return repo_photos.get_transformed_photos(photo, db)


@router.get(
    "/transformations/{transformed_id}/qrcode",
    response_class=Response,
    responses={200: {"content": {"image/png": {}}}},
    summary="QR-код із посиланням на змінену версію",
)
def read_qr_code(transformed_id: int, db: Session = Depends(get_db)):
    transformed = repo_photos.get_transformed_photo(transformed_id, db)
    if transformed is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Transformation not found"
        )
    return Response(
        images.make_qr_code(transformed.transformed_url), media_type="image/png"
    )
