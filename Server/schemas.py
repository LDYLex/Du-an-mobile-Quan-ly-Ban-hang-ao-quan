from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# ==========================================
# Auth / Người dùng
# ==========================================
class NguoiDungCreate(BaseModel):
    email: EmailStr
    mat_khau: str = Field(min_length=6, max_length=72)
    ho_va_ten: str = Field(min_length=1, max_length=100)
    so_dien_thoai: Optional[str] = Field(default=None, max_length=20)


class NguoiDungResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    ma_nguoi_dung: int
    email: EmailStr
    ho_va_ten: str
    so_dien_thoai: Optional[str] = None
    gioi_tinh: Optional[int] = None
    ngay_sinh: Optional[date] = None
    vai_tro: str


class LoginRequest(BaseModel):
    email: EmailStr
    mat_khau: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    ma_nguoi_dung: int
    email: EmailStr
    vai_tro: str
    ho_va_ten: str
    so_dien_thoai: Optional[str] = None


# ==========================================
# Danh mục & Sản phẩm
# ==========================================
class DanhMucCreate(BaseModel):
    ten_danh_muc: str = Field(min_length=1, max_length=100)
    anh_dai_dien: Optional[str] = None
    ma_danh_muc_cha: Optional[int] = None


class DanhMucResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    ma_danh_muc: int
    ten_danh_muc: str
    anh_dai_dien: Optional[str] = None
    ma_danh_muc_cha: Optional[int] = None


class BienTheInput(BaseModel):
    ma_bien_the: Optional[int] = None
    ten_mau_sac: str = Field(min_length=1, max_length=50)
    kich_co: str = Field(min_length=1, max_length=20)
    so_luong_ton_kho: int = Field(ge=0, default=0)


class BienTheResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    ma_bien_the: int
    ten_mau_sac: str
    kich_co: str
    so_luong_ton_kho: int


class SanPhamCreate(BaseModel):
    ma_danh_muc: int
    ten_san_pham: str = Field(min_length=1, max_length=255)
    gia_ban_niem_yet: float = Field(gt=0)
    mo_ta_chi_tiet: Optional[str] = None
    anh_urls: List[str] = Field(default_factory=list)
    bien_thes: List[BienTheInput] = Field(default_factory=list)


class SanPhamUpdate(BaseModel):
    ma_danh_muc: Optional[int] = None
    ten_san_pham: Optional[str] = Field(default=None, min_length=1, max_length=255)
    gia_ban_niem_yet: Optional[float] = Field(default=None, gt=0)
    mo_ta_chi_tiet: Optional[str] = None
    dang_ban: Optional[bool] = None
    anh_urls: Optional[List[str]] = None
    bien_thes: Optional[List[BienTheInput]] = None


class SanPhamResponse(BaseModel):
    ma_san_pham: int
    ma_danh_muc: int
    ten_danh_muc: Optional[str] = None
    ten_san_pham: str
    gia_ban_niem_yet: float
    mo_ta_chi_tiet: Optional[str] = None
    dang_ban: bool
    ngay_tao: Optional[datetime] = None
    anh_urls: List[str] = Field(default_factory=list)
    bien_thes: List[BienTheResponse] = Field(default_factory=list)
    tong_ton_kho: int = 0


# ==========================================
# Giỏ hàng
# ==========================================
class CartItemAdd(BaseModel):
    ma_bien_the: int
    so_luong: int = Field(gt=0, default=1)


class CartItemUpdate(BaseModel):
    so_luong: int = Field(gt=0)


class CartItemResponse(BaseModel):
    ma_chi_tiet_gio_hang: int
    ma_bien_the: int
    ma_san_pham: int
    ten_san_pham: str
    anh_dai_dien: Optional[str] = None
    ten_mau_sac: str
    kich_co: str
    don_gia: float
    so_luong: int
    so_luong_ton_kho: int
    thanh_tien: float


class CartResponse(BaseModel):
    items: List[CartItemResponse] = Field(default_factory=list)
    tong_so_luong: int = 0
    tong_tien: float = 0.0


# ==========================================
# Đơn hàng / Hóa đơn / Thanh toán
# ==========================================
class DirectOrderItem(BaseModel):
    ma_bien_the: int
    so_luong: int = Field(gt=0)


class OrderCreate(BaseModel):
    ten_nguoi_nhan: str = Field(min_length=1, max_length=100)
    sdt_nguoi_nhan: str = Field(min_length=6, max_length=20)
    dia_chi_giao_hang: str = Field(min_length=3, max_length=255)
    phuong_thuc_thanh_toan: str = Field(default="COD", pattern="^(COD|BANK_TRANSFER)$")
    # Nếu truyền items thì đặt mua trực tiếp; nếu để trống thì lấy từ giỏ hàng
    items: Optional[List[DirectOrderItem]] = None


class OrderItemResponse(BaseModel):
    ma_chi_tiet_don_hang: int
    ma_bien_the: int
    ten_san_pham_luu_vet: str
    thuoc_tinh_luu_vet: str
    don_gia_luu_vet: float
    so_luong_mua: int
    thanh_tien: float


class ShippingResponse(BaseModel):
    ten_nguoi_nhan: str
    sdt_nguoi_nhan: str
    dia_chi_giao_hang: str
    ten_ben_van_chuyen: Optional[str] = None
    ma_van_don: Optional[str] = None


class OrderResponse(BaseModel):
    ma_don_hang: int
    ma_dinh_danh_don: str
    ma_nguoi_dat: int
    ten_nguoi_dat: Optional[str] = None
    email_nguoi_dat: Optional[str] = None
    tong_tien_thanh_toan: float
    trang_thai_don_hang: str
    phuong_thuc_thanh_toan: str
    trang_thai_thanh_toan: str
    ngay_tao: Optional[datetime] = None
    van_chuyen: Optional[ShippingResponse] = None
    items: List[OrderItemResponse] = Field(default_factory=list)


class AdminOrderUpdate(BaseModel):
    trang_thai_don_hang: Optional[str] = None
    trang_thai_thanh_toan: Optional[str] = None
    ten_ben_van_chuyen: Optional[str] = None
    ma_van_don: Optional[str] = None


class AdminOrderSummary(BaseModel):
    tong_don_hang: int
    doanh_thu_da_thanh_toan: float
    don_cho_xu_ly: int
    don_hoan_thanh: int
    orders: List[OrderResponse]
