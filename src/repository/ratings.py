from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from src.database.models import Photo, Rating, User


def get_rating(rating_id: int, db: Session) -> Rating | None:
    return db.get(Rating, rating_id)


def get_photo_ratings(photo: Photo, db: Session) -> list[Rating]:
    query = (
        select(Rating)
        .where(Rating.photo_id == photo.id)
        .options(selectinload(Rating.user))
        .order_by(Rating.id)
    )
    return list(db.scalars(query))


def create_rating(photo: Photo, user: User, score: int, db: Session) -> Rating | None:
    """Повертає None, якщо користувач уже оцінив це фото."""
    rating = Rating(photo_id=photo.id, user_id=user.id, score=score)
    db.add(rating)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return None
    db.refresh(rating)
    return rating


def delete_rating(rating: Rating, db: Session) -> None:
    db.delete(rating)
    db.commit()
