from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from src.database.models import Photo, Rating, Tag, TransformedPhoto, User

# середня оцінка рахується підзапитом, щоб не робити окремий запит на кожне фото
average_rating = (
    select(func.avg(Rating.score))
    .where(Rating.photo_id == Photo.id)
    .correlate(Photo)
    .scalar_subquery()
)


def get_photo(unique_id: str, db: Session) -> Photo | None:
    return db.scalar(select(Photo).where(Photo.unique_id == unique_id))


def get_rating(photo: Photo, db: Session) -> float | None:
    return db.scalar(select(func.avg(Rating.score)).where(Rating.photo_id == photo.id))


def get_or_create_tags(names: list[str], db: Session) -> list[Tag]:
    tags = []
    for name in names:
        tag = db.scalar(select(Tag).where(Tag.name == name))
        if tag is None:
            tag = Tag(name=name)
            try:
                with db.begin_nested():
                    db.add(tag)
            except IntegrityError:
                # такий тег щойно створив інший запит
                tag = db.scalar(select(Tag).where(Tag.name == name))
        tags.append(tag)
    return tags


def create_photo(
    user: User,
    image_url: str,
    public_id: str,
    description: str | None,
    tags: list[str],
    db: Session,
) -> Photo:
    photo = Photo(
        user_id=user.id,
        image_url=image_url,
        public_id=public_id,
        description=description,
        tags=get_or_create_tags(tags, db),
    )
    db.add(photo)
    db.commit()
    db.refresh(photo)
    return photo


def update_photo(photo: Photo, data: dict, db: Session) -> Photo:
    if "description" in data:
        photo.description = data["description"]
    if data.get("tags") is not None:
        photo.tags = get_or_create_tags(data["tags"], db)
    photo.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(photo)
    return photo


def delete_photo(photo: Photo, db: Session) -> None:
    db.delete(photo)
    db.commit()


def search_photos(
    db: Session,
    keyword: str | None = None,
    tag: str | None = None,
    username: str | None = None,
    min_rating: float | None = None,
    max_rating: float | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    sort: str = "date",
    order: str = "desc",
    limit: int = 20,
    offset: int = 0,
) -> tuple[int, list[tuple[Photo, float | None]]]:
    conditions = []
    if keyword:
        conditions.append(Photo.description.icontains(keyword, autoescape=True))
    if tag:
        conditions.append(Photo.tags.any(Tag.name == tag))
    if username:
        conditions.append(Photo.user.has(User.username == username))
    if min_rating is not None:
        conditions.append(average_rating >= min_rating)
    if max_rating is not None:
        conditions.append(average_rating <= max_rating)
    if date_from:
        start = datetime.combine(date_from, time.min, tzinfo=timezone.utc)
        conditions.append(Photo.created_at >= start)
    if date_to:
        end = datetime.combine(date_to, time.min, tzinfo=timezone.utc) + timedelta(days=1)
        conditions.append(Photo.created_at < end)

    total = db.scalar(select(func.count(Photo.id)).where(*conditions)) or 0

    column = average_rating if sort == "rating" else Photo.created_at
    column = column.asc() if order == "asc" else column.desc()
    rows = db.execute(
        select(Photo, average_rating)
        .where(*conditions)
        .options(selectinload(Photo.tags), selectinload(Photo.user))
        .order_by(column.nulls_last(), Photo.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return total, [(photo, rating) for photo, rating in rows]


def create_transformed_photo(
    photo: Photo, url: str, params: str, db: Session
) -> TransformedPhoto:
    transformed = TransformedPhoto(
        photo_id=photo.id, transformed_url=url, transformation_params=params
    )
    db.add(transformed)
    db.commit()
    db.refresh(transformed)
    return transformed


def get_transformed_photo(transformed_id: int, db: Session) -> TransformedPhoto | None:
    return db.get(TransformedPhoto, transformed_id)


def get_transformed_photos(photo: Photo, db: Session) -> list[TransformedPhoto]:
    query = (
        select(TransformedPhoto)
        .where(TransformedPhoto.photo_id == photo.id)
        .order_by(TransformedPhoto.id)
    )
    return list(db.scalars(query))
