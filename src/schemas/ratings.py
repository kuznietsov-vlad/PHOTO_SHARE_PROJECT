from datetime import datetime

from pydantic import BaseModel, Field


class RatingSchema(BaseModel):
    score: int = Field(ge=1, le=5)


class RatingResponseSchema(BaseModel):
    id: int
    score: int
    username: str
    created_at: datetime
