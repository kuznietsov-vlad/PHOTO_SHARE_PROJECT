from datetime import datetime
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

MAX_TAGS = 5
MAX_TAG_LENGTH = 50
MAX_DESCRIPTION = 2000


def normalize_tags(tags: list[str]) -> list[str]:
    """Малі літери, без # на початку, без порожніх і повторів."""
    result: list[str] = []
    for tag in tags:
        name = tag.strip().lstrip("#").strip().lower()
        if not name or name in result:
            continue
        if len(name) > MAX_TAG_LENGTH:
            raise ValueError(f"Tag must be at most {MAX_TAG_LENGTH} characters long")
        result.append(name)
    if len(result) > MAX_TAGS:
        raise ValueError(f"Photo can have at most {MAX_TAGS} tags")
    return result


class PhotoUpdateSchema(BaseModel):
    description: str | None = Field(default=None, max_length=MAX_DESCRIPTION)
    tags: list[str] | None = None

    @field_validator("tags")
    @classmethod
    def check_tags(cls, value: list[str] | None) -> list[str] | None:
        return None if value is None else normalize_tags(value)


class PhotoResponseSchema(BaseModel):
    unique_id: str
    image_url: str
    description: str | None
    username: str
    tags: list[str]
    rating: float | None
    created_at: datetime
    updated_at: datetime


class PhotoListSchema(BaseModel):
    total: int
    items: list[PhotoResponseSchema]


class CropMode(str, Enum):
    fill = "fill"
    fit = "fit"
    scale = "scale"
    thumb = "thumb"


class Effect(str, Enum):
    grayscale = "grayscale"
    sepia = "sepia"
    cartoonify = "cartoonify"
    blur = "blur"


class TransformationSchema(BaseModel):
    width: int | None = Field(default=None, ge=1, le=4000)
    height: int | None = Field(default=None, ge=1, le=4000)
    crop: CropMode | None = None
    gravity: Literal["auto", "face", "center"] | None = None
    effect: Effect | None = None
    angle: int | None = Field(default=None, ge=-360, le=360)
    radius: int | Literal["max"] | None = None

    model_config = ConfigDict(use_enum_values=True, extra="forbid")

    @field_validator("radius")
    @classmethod
    def check_radius(cls, value: int | str | None) -> int | str | None:
        if isinstance(value, int) and not 0 <= value <= 2000:
            raise ValueError("Radius must be between 0 and 2000 or 'max'")
        return value

    @model_validator(mode="after")
    def check_combination(self) -> "TransformationSchema":
        if not self.model_dump(exclude_none=True):
            raise ValueError("At least one parameter is required")
        if self.crop and not (self.width or self.height):
            raise ValueError("Crop needs width or height")
        if self.gravity and self.crop not in ("fill", "thumb"):
            raise ValueError("Gravity works only with crop 'fill' or 'thumb'")
        return self


class TransformedPhotoSchema(BaseModel):
    id: int
    transformed_url: str
    transformation_params: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
