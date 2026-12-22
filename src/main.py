import logging

from fastapi import Depends, FastAPI, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from src.database.db import get_db
from src.routes import auth, comments, photos, ratings, users

logger = logging.getLogger(__name__)

TAGS = [
    {"name": "Auth", "description": "Реєстрація, вхід, оновлення токенів і вихід"},
    {"name": "Users", "description": "Профілі, бан і ролі"},
    {"name": "Photos", "description": "Фото, теги, пошук, трансформації та QR-коди"},
    {"name": "Comments", "description": "Коментарі під фото"},
    {"name": "Ratings", "description": "Оцінки від 1 до 5"},
    {"name": "System", "description": "Перевірка стану сервісу"},
]


class ErrorSchema(BaseModel):
    detail: str


# помилки, які можуть повернути майже всі маршрути, щоб їх було видно у Swagger
ERRORS = {
    401: {"model": ErrorSchema, "description": "Немає токена або він недійсний"},
    403: {"model": ErrorSchema, "description": "Не вистачає прав"},
    404: {"model": ErrorSchema, "description": "Не знайдено"},
}

app = FastAPI(
    openapi_tags=TAGS,
    title="PhotoShare API",
    description="REST API для завантаження, трансформації, коментування та оцінювання світлин.",
    version="1.0.0",
)


for module in (auth, users, photos, comments, ratings):
    app.include_router(module.router, responses=ERRORS)


@app.get("/api/healthchecker", tags=["System"])
def healthchecker(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError as e:
        logger.exception("Database is unavailable")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is unavailable",
        ) from e
    return {"message": "PhotoShare API is running and connected to PostgreSQL"}
