import io
import logging
import uuid

import cloudinary
import cloudinary.uploader
import qrcode
from cloudinary.exceptions import Error as CloudinaryError
from fastapi import HTTPException, UploadFile, status
from PIL import Image

from src.conf.config import settings

logger = logging.getLogger(__name__)

MAX_FILE_SIZE = 10 * 1024 * 1024
ALLOWED_FORMATS = ("JPEG", "PNG", "WEBP")

cloudinary.config(
    cloud_name=settings.cloudinary_name,
    api_key=settings.cloudinary_api_key,
    api_secret=settings.cloudinary_api_secret,
    secure=True,
)


def _check_config() -> None:
    if not (
        settings.cloudinary_name
        and settings.cloudinary_api_key
        and settings.cloudinary_api_secret
    ):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Image storage is not configured",
        )


def read_image(file: UploadFile) -> bytes:
    content = file.file.read(MAX_FILE_SIZE + 1)
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail="Image must be at most 10 MB")
    try:
        # формат беремо з самого файлу, бо розширення і content-type можна підробити
        with Image.open(io.BytesIO(content), formats=ALLOWED_FORMATS) as image:
            image.verify()
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Only JPEG, PNG and WebP images are allowed",
        ) from e
    return content


def upload_image(content: bytes) -> tuple[str, str]:
    """Повертає посилання на фото і його public_id у Cloudinary."""
    _check_config()
    public_id = f"photoshare/{uuid.uuid4().hex}"
    try:
        result = cloudinary.uploader.upload(io.BytesIO(content), public_id=public_id)
    except CloudinaryError as e:
        logger.exception("Cloudinary upload failed")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail="Image storage error"
        ) from e
    return result["secure_url"], result["public_id"]


def delete_image(public_id: str) -> None:
    _check_config()
    try:
        cloudinary.uploader.destroy(public_id, invalidate=True)
    except CloudinaryError as e:
        logger.exception("Cloudinary delete failed")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail="Image storage error"
        ) from e


def build_transformed_url(public_id: str, params: dict) -> str:
    _check_config()
    options = dict(params)
    if "effect" in options:
        effect = options["effect"]
        options["effect"] = "blur:300" if effect == "blur" else effect
    if ("width" in options or "height" in options) and "crop" not in options:
        options["crop"] = "scale"
    # поворот іде окремим кроком, щоб розмір рахувався до нього
    angle = options.pop("angle", None)
    steps = [step for step in (options, {"angle": angle} if angle else None) if step]
    return cloudinary.CloudinaryImage(public_id).build_url(transformation=steps)


def make_qr_code(url: str) -> bytes:
    buffer = io.BytesIO()
    qrcode.make(url).save(buffer, format="PNG")
    return buffer.getvalue()
