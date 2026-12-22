from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from src.database.models import Comment, Photo, User


def get_comment(comment_id: int, db: Session) -> Comment | None:
    return db.get(Comment, comment_id)


def get_photo_comments(
    photo: Photo, limit: int, offset: int, db: Session
) -> list[Comment]:
    query = (
        select(Comment)
        .where(Comment.photo_id == photo.id)
        .options(selectinload(Comment.user))
        .order_by(Comment.id)
        .limit(limit)
        .offset(offset)
    )
    return list(db.scalars(query))


def create_comment(photo: Photo, user: User, text: str, db: Session) -> Comment:
    comment = Comment(photo_id=photo.id, user_id=user.id, text=text)
    db.add(comment)
    db.commit()
    db.refresh(comment)
    return comment


def update_comment(comment: Comment, text: str, db: Session) -> Comment:
    comment.text = text
    comment.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(comment)
    return comment


def delete_comment(comment: Comment, db: Session) -> None:
    db.delete(comment)
    db.commit()
