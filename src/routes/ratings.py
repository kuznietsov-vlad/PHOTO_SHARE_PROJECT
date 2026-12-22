from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from src.database.db import get_db
from src.database.models import Photo, Rating, RoleEnum, User
from src.repository import ratings as repo_ratings
from src.routes.photos import get_photo_or_404
from src.schemas.ratings import RatingResponseSchema, RatingSchema
from src.services.auth import RoleChecker, get_current_user

router = APIRouter(prefix="/api", tags=["Ratings"])
staff_only = RoleChecker([RoleEnum.moderator, RoleEnum.admin])


def build_response(rating: Rating) -> RatingResponseSchema:
    return RatingResponseSchema(
        id=rating.id,
        score=rating.score,
        username=rating.user.username,
        created_at=rating.created_at,
    )


@router.post(
    "/photos/{unique_id}/ratings",
    response_model=RatingResponseSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Оцінка чужого фото від 1 до 5",
)
def create_rating(
    body: RatingSchema,
    photo: Photo = Depends(get_photo_or_404),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if photo.user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You cannot rate your own photo",
        )
    rating = repo_ratings.create_rating(photo, current_user, body.score, db)
    if rating is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You have already rated this photo",
        )
    return build_response(rating)


@router.get(
    "/photos/{unique_id}/ratings",
    response_model=list[RatingResponseSchema],
    dependencies=[Depends(staff_only)],
    summary="Хто як оцінив фото (moderator або admin)",
)
def list_ratings(
    photo: Photo = Depends(get_photo_or_404), db: Session = Depends(get_db)
):
    return [build_response(r) for r in repo_ratings.get_photo_ratings(photo, db)]


@router.delete(
    "/ratings/{rating_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(staff_only)],
    summary="Видалення оцінки (moderator або admin)",
)
def delete_rating(rating_id: int, db: Session = Depends(get_db)):
    rating = repo_ratings.get_rating(rating_id, db)
    if rating is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Rating not found"
        )
    repo_ratings.delete_rating(rating, db)
