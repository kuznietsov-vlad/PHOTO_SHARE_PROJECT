import logging

from fastapi import Depends, FastAPI, HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from src.database.db import get_db
from src.routes import auth, comments, photos, ratings, users

logger = logging.getLogger(__name__)

app = FastAPI(
    title="PhotoShare API",
    description="REST API для завантаження, трансформації, коментування та оцінювання світлин.",
    version="1.0.0",
)

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(photos.router)
app.include_router(comments.router)
app.include_router(ratings.router)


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
