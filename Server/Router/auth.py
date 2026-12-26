import os
from datetime import datetime, timedelta, timezone

import bcrypt
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from Connection.connection import get_db
from Model.model import GioHang, NguoiDung, VaiTro
from schemas import LoginRequest, NguoiDungCreate, NguoiDungResponse, TokenResponse

router = APIRouter(prefix="/api/auth", tags=["Auth"])

JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY") or os.getenv("key") or "dev-secret-change-me-in-production"
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM") or os.getenv("kieu") or "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES") or os.getenv("min") or "1440")

# Phòng trường hợp file .env cũ ghi đảo giữa key và kieu (vd key="HS256")
_VALID_ALGS = {"HS256", "HS384", "HS512"}
if JWT_ALGORITHM not in _VALID_ALGS and JWT_SECRET_KEY in _VALID_ALGS:
    JWT_SECRET_KEY, JWT_ALGORITHM = JWT_ALGORITHM, JWT_SECRET_KEY
if JWT_ALGORITHM not in _VALID_ALGS:
    JWT_ALGORITHM = "HS256"

bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    raw = password.encode("utf-8")[:72]
    return bcrypt.hashpw(raw, bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8")[:72], hashed_password.encode("utf-8"))
    except ValueError:
        return False


def create_access_token(user_id: int, role: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": str(user_id),
        "role": role,
        "exp": expire,
    }
    return jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> NguoiDung:
    if not credentials or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Vui lòng đăng nhập để tiếp tục",
        )
    try:
        payload = jwt.decode(credentials.credentials, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
        user_id_str = payload.get("sub")
        if not user_id_str:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token không hợp lệ")
        user_id = int(user_id_str)
    except (JWTError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token không hợp lệ hoặc đã hết hạn",
        )

    user = db.query(NguoiDung).filter(NguoiDung.ma_nguoi_dung == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Tài khoản không tồn tại")
    return user


def require_admin(current_user: NguoiDung = Depends(get_current_user)) -> NguoiDung:
    if current_user.vai_tro not in (VaiTro.ADMIN, VaiTro.STAFF):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Bạn không có quyền thực hiện thao tác này (yêu cầu Admin/Staff)",
        )
    return current_user


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: NguoiDungCreate, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    if db.query(NguoiDung).filter(NguoiDung.email == email).first():
        raise HTTPException(status_code=400, detail="Email đã được đăng ký")

    phone = payload.so_dien_thoai.strip() if payload.so_dien_thoai else None
    if phone == "":
        phone = None
    if phone and db.query(NguoiDung).filter(NguoiDung.so_dien_thoai == phone).first():
        raise HTTPException(status_code=400, detail="Số điện thoại đã được sử dụng")

    user = NguoiDung(
        email=email,
        so_dien_thoai=phone,
        mat_khau_ma_hoa=hash_password(payload.mat_khau),
        ho_va_ten=payload.ho_va_ten.strip(),
        vai_tro=VaiTro.CUSTOMER,
    )
    db.add(user)
    db.flush()
    db.add(GioHang(ma_nguoi_dung=user.ma_nguoi_dung))
    db.commit()
    db.refresh(user)

    token = create_access_token(user.ma_nguoi_dung, user.vai_tro.value)
    return TokenResponse(
        access_token=token,
        ma_nguoi_dung=user.ma_nguoi_dung,
        email=user.email,
        vai_tro=user.vai_tro.value,
        ho_va_ten=user.ho_va_ten,
        so_dien_thoai=user.so_dien_thoai,
    )


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    user = db.query(NguoiDung).filter(NguoiDung.email == email).first()
    if not user or not verify_password(payload.mat_khau, user.mat_khau_ma_hoa):
        raise HTTPException(status_code=401, detail="Email hoặc mật khẩu không đúng")

    token = create_access_token(user.ma_nguoi_dung, user.vai_tro.value)
    return TokenResponse(
        access_token=token,
        ma_nguoi_dung=user.ma_nguoi_dung,
        email=user.email,
        vai_tro=user.vai_tro.value,
        ho_va_ten=user.ho_va_ten,
        so_dien_thoai=user.so_dien_thoai,
    )


@router.get("/me", response_model=NguoiDungResponse)
def me(current_user: NguoiDung = Depends(get_current_user)):
    return NguoiDungResponse(
        ma_nguoi_dung=current_user.ma_nguoi_dung,
        email=current_user.email,
        ho_va_ten=current_user.ho_va_ten,
        so_dien_thoai=current_user.so_dien_thoai,
        gioi_tinh=current_user.gioi_tinh,
        ngay_sinh=current_user.ngay_sinh,
        vai_tro=current_user.vai_tro.value,
    )
