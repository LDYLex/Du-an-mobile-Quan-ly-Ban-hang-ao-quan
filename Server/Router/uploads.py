import os

import cloudinary
import cloudinary.uploader
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from Model.model import NguoiDung
from Router.auth import require_admin

router = APIRouter(prefix="/api/uploads", tags=["Uploads"])

ALLOWED_CONTENT_TYPES = {
    "image/jpeg",
    "image/jpg",
    "image/png",
    "image/webp",
    "image/gif",
}
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB


def _configure_cloudinary() -> str:
    cloud_name = os.getenv("CLOUDINARY_CLOUD_NAME", "").strip()
    api_key = os.getenv("CLOUDINARY_API_KEY", "").strip()
    api_secret = os.getenv("CLOUDINARY_API_SECRET", "").strip()
    folder = os.getenv("CLOUDINARY_FOLDER", "shop_ao_quan/products").strip() or "shop_ao_quan/products"

    if not cloud_name or not api_key or not api_secret:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Chưa cấu hình Cloudinary trên server. "
                "Vui lòng thêm CLOUDINARY_CLOUD_NAME, CLOUDINARY_API_KEY, CLOUDINARY_API_SECRET "
                "vào file .env hoặc Render Environment Variables."
            ),
        )

    cloudinary.config(
        cloud_name=cloud_name,
        api_key=api_key,
        api_secret=api_secret,
        secure=True,
    )
    return folder


@router.post("/image")
async def upload_product_image(
    file: UploadFile = File(...),
    _: NguoiDung = Depends(require_admin),
):
    content_type = (file.content_type or "").lower()
    ext = os.path.splitext((file.filename or "").lower())[1]
    is_valid_type = content_type in ALLOWED_CONTENT_TYPES
    is_octet_with_valid_ext = (
        content_type in {"", "application/octet-stream"} and ext in ALLOWED_EXTENSIONS
    )
    if not (is_valid_type or is_octet_with_valid_ext):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Chỉ hỗ trợ file ảnh (JPG, PNG, WEBP, GIF)",
        )

    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="File ảnh rỗng")
    if len(data) > MAX_FILE_SIZE_BYTES:
        raise HTTPException(status_code=400, detail="Kích thước ảnh tối đa là 10MB")

    folder = _configure_cloudinary()

    try:
        result = cloudinary.uploader.upload(
            data,
            folder=folder,
            resource_type="image",
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Tải ảnh lên Cloudinary thất bại: {e}",
        )

    url = result.get("secure_url") or result.get("url")
    if not url:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Cloudinary không trả về đường dẫn ảnh",
        )

    return {
        "url": url,
        "public_id": result.get("public_id"),
    }
