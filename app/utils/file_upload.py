import io
import logging
import uuid
from pathlib import Path
from typing import Tuple

import cloudinary
import cloudinary.uploader
from fastapi import HTTPException, UploadFile, status

from app.core.config import settings

logger = logging.getLogger("nour_distribution")

# Define upload directory (legacy local fallback / migration source)
UPLOAD_DIR = Path("static/products")
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".jfif", ".png", ".webp", ".gif", ".avif", ".heic", ".heif", ".bmp"}
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5MB


def is_cloudinary_configured() -> bool:
    return bool(
        settings.CLOUDINARY_CLOUD_NAME
        and settings.CLOUDINARY_API_KEY
        and settings.CLOUDINARY_API_SECRET
    )


def configure_cloudinary() -> None:
    if not is_cloudinary_configured():
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Le stockage d'images Cloudinary n'est pas configuré.",
        )
    cloudinary.config(
        cloud_name=settings.CLOUDINARY_CLOUD_NAME,
        api_key=settings.CLOUDINARY_API_KEY,
        api_secret=settings.CLOUDINARY_API_SECRET,
        secure=True,
    )


def validate_image_file(file: UploadFile) -> None:
    """Validate uploaded image file"""
    filename = file.filename or ""
    file_ext = Path(filename).suffix.lower()
    content_type = (file.content_type or "").lower()
    if file_ext not in ALLOWED_EXTENSIONS and not content_type.startswith("image/"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Type de fichier invalide. Types autorisés : {', '.join(sorted(ALLOWED_EXTENSIONS))}",
        )


def upload_bytes_to_cloudinary(
    contents: bytes,
    subfolder: str = "",
    public_id: str | None = None,
) -> Tuple[str, str]:
    """Upload raw image bytes to Cloudinary and return (secure_url, public_id)."""
    configure_cloudinary()
    folder = f"nour-distribution/products/{subfolder}".strip("/") if subfolder else "nour-distribution/products"
    generated_id = public_id or str(uuid.uuid4())
    result = cloudinary.uploader.upload(
        io.BytesIO(contents),
        folder=folder,
        public_id=generated_id,
        resource_type="image",
        overwrite=True,
    )
    return result["secure_url"], result["public_id"]


async def save_upload_file(file: UploadFile, subfolder: str = "") -> Tuple[str, str]:
    """
    Validate and upload an image file to Cloudinary.

    Returns:
        (secure_url, public_id)
    """
    validate_image_file(file)

    try:
        contents = await file.read()

        if len(contents) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Fichier trop volumineux. Taille maximale : {MAX_FILE_SIZE // (1024 * 1024)} Mo",
            )

        return upload_bytes_to_cloudinary(contents, subfolder=subfolder)
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Erreur lors de l'envoi de l'image vers Cloudinary: %s", e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Erreur lors de l'enregistrement de l'image.",
        )
    finally:
        await file.seek(0)


def delete_cloudinary_image(public_id: str) -> bool:
    """Delete an image from Cloudinary by its public_id."""
    if not public_id or not is_cloudinary_configured():
        return False
    try:
        configure_cloudinary()
        res = cloudinary.uploader.destroy(public_id, resource_type="image")
        return res.get("result") in ("ok", "not found")
    except Exception as e:
        logger.warning("Failed to delete Cloudinary image %s: %s", public_id, e)
        return False


def delete_file(file_path: str) -> bool:
    """Delete a legacy file from the static directory."""
    try:
        full_path = Path("static") / file_path
        if full_path.exists():
            full_path.unlink()
            return True
        return False
    except Exception:
        return False
