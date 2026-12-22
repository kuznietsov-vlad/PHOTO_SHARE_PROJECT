from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, StringConstraints


class CommentSchema(BaseModel):
    text: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)
    ]


class CommentResponseSchema(BaseModel):
    id: int
    text: str
    username: str
    created_at: datetime
    updated_at: datetime
