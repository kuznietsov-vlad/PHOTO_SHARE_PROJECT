from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from src.database.db import get_db
from src.database.models import Comment, Photo, RoleEnum, User
from src.repository import comments as repo_comments
from src.routes.photos import get_photo_or_404
from src.schemas.comments import CommentResponseSchema, CommentSchema
from src.services.auth import RoleChecker, get_current_user

router = APIRouter(prefix="/api", tags=["Comments"])
staff_only = RoleChecker([RoleEnum.moderator, RoleEnum.admin])


def get_comment_or_404(comment_id: int, db: Session = Depends(get_db)) -> Comment:
    comment = repo_comments.get_comment(comment_id, db)
    if comment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Comment not found"
        )
    return comment


def build_response(comment: Comment) -> CommentResponseSchema:
    return CommentResponseSchema(
        id=comment.id,
        text=comment.text,
        username=comment.user.username,
        created_at=comment.created_at,
        updated_at=comment.updated_at,
    )


@router.post(
    "/photos/{unique_id}/comments",
    response_model=CommentResponseSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Новий коментар під фото",
)
def create_comment(
    body: CommentSchema,
    photo: Photo = Depends(get_photo_or_404),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return build_response(
        repo_comments.create_comment(photo, current_user, body.text, db)
    )


@router.get(
    "/photos/{unique_id}/comments",
    response_model=list[CommentResponseSchema],
    summary="Коментарі під фото",
)
def list_comments(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    photo: Photo = Depends(get_photo_or_404),
    db: Session = Depends(get_db),
):
    comments = repo_comments.get_photo_comments(photo, limit, offset, db)
    return [build_response(comment) for comment in comments]


@router.put(
    "/comments/{comment_id}",
    response_model=CommentResponseSchema,
    summary="Зміна свого коментаря",
)
def update_comment(
    body: CommentSchema,
    comment: Comment = Depends(get_comment_or_404),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if comment.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can edit only your own comments",
        )
    return build_response(repo_comments.update_comment(comment, body.text, db))


@router.delete(
    "/comments/{comment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(staff_only)],
    summary="Видалення коментаря (moderator або admin)",
)
def delete_comment(
    comment: Comment = Depends(get_comment_or_404), db: Session = Depends(get_db)
):
    repo_comments.delete_comment(comment, db)
