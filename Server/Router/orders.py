import uuid
from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from Connection.connection import get_db
from Model.model import (
    BienTheSanPham,
    ChiTietDonHang,
    ChiTietGioHang,
    DonHang,
    GioHang,
    NguoiDung,
    TrangThaiDonHang,
    TrangThaiThanhToan,
    VaiTro,
    VanChuyen,
)
from Router.auth import get_current_user, require_admin
from schemas import (
    AdminOrderSummary,
    AdminOrderUpdate,
    OrderCreate,
    OrderItemResponse,
    OrderResponse,
    ShippingResponse,
)

router = APIRouter(prefix="/api", tags=["Orders"])


def _serialize_order(o: DonHang) -> OrderResponse:
    items = [
        OrderItemResponse(
            ma_chi_tiet_don_hang=i.ma_chi_tiet_don_hang,
            ma_bien_the=i.ma_bien_the,
            ten_san_pham_luu_vet=i.ten_san_pham_luu_vet,
            thuoc_tinh_luu_vet=i.thuoc_tinh_luu_vet,
            don_gia_luu_vet=float(i.don_gia_luu_vet),
            so_luong_mua=i.so_luong_mua,
            thanh_tien=float(i.don_gia_luu_vet) * i.so_luong_mua,
        )
        for i in o.chi_tiet_don_hangs
    ]
    shipping = None
    if o.van_chuyen:
        shipping = ShippingResponse(
            ten_nguoi_nhan=o.van_chuyen.ten_nguoi_nhan,
            sdt_nguoi_nhan=o.van_chuyen.sdt_nguoi_nhan,
            dia_chi_giao_hang=o.van_chuyen.dia_chi_giao_hang,
            ten_ben_van_chuyen=o.van_chuyen.ten_ben_van_chuyen,
            ma_van_don=o.van_chuyen.ma_van_don,
        )
    return OrderResponse(
        ma_don_hang=o.ma_don_hang,
        ma_dinh_danh_don=o.ma_dinh_danh_don,
        ma_nguoi_dat=o.ma_nguoi_dat,
        ten_nguoi_dat=o.nguoi_dung.ho_va_ten if o.nguoi_dung else None,
        email_nguoi_dat=o.nguoi_dung.email if o.nguoi_dung else None,
        tong_tien_thanh_toan=float(o.tong_tien_thanh_toan),
        trang_thai_don_hang=o.trang_thai_don_hang.value,
        phuong_thuc_thanh_toan=o.phuong_thuc_thanh_toan,
        trang_thai_thanh_toan=o.trang_thai_thanh_toan.value,
        ngay_tao=o.ngay_tao,
        van_chuyen=shipping,
        items=items,
    )


def _restore_stock(db: Session, order: DonHang):
    for item in order.chi_tiet_don_hangs:
        variant = db.query(BienTheSanPham).filter(BienTheSanPham.ma_bien_the == item.ma_bien_the).first()
        if variant:
            variant.so_luong_ton_kho += item.so_luong_mua


def _load_order(db: Session, order_id: int) -> DonHang | None:
    return (
        db.query(DonHang)
        .options(
            joinedload(DonHang.nguoi_dung),
            joinedload(DonHang.chi_tiet_don_hangs),
            joinedload(DonHang.van_chuyen),
        )
        .filter(DonHang.ma_don_hang == order_id)
        .first()
    )


@router.post("/orders", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
def create_order(
    payload: OrderCreate,
    current_user: NguoiDung = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from_cart = False
    cart = None
    requested: list[tuple[int, int]] = []

    if payload.items and len(payload.items) > 0:
        requested = [(it.ma_bien_the, it.so_luong) for it in payload.items]
    else:
        from_cart = True
        cart = db.query(GioHang).filter(GioHang.ma_nguoi_dung == current_user.ma_nguoi_dung).first()
        if not cart:
            raise HTTPException(status_code=400, detail="Giỏ hàng trống")
        cart_items = db.query(ChiTietGioHang).filter(ChiTietGioHang.ma_gio_hang == cart.ma_gio_hang).all()
        if not cart_items:
            raise HTTPException(status_code=400, detail="Giỏ hàng trống")
        requested = [(ci.ma_bien_the, ci.so_luong) for ci in cart_items]

    # Gộp số lượng nếu trùng biến thể
    merged: dict[int, int] = {}
    for vid, qty in requested:
        merged[vid] = merged.get(vid, 0) + qty

    total = Decimal("0.00")
    order_details: list[ChiTietDonHang] = []

    for vid, qty in merged.items():
        variant = (
            db.query(BienTheSanPham)
            .options(joinedload(BienTheSanPham.san_pham))
            .filter(BienTheSanPham.ma_bien_the == vid)
            .first()
        )
        if not variant or not variant.san_pham.dang_ban:
            raise HTTPException(status_code=400, detail=f"Sản phẩm (biến thể #{vid}) không còn bán")
        if variant.so_luong_ton_kho < qty:
            raise HTTPException(
                status_code=400,
                detail=f"{variant.san_pham.ten_san_pham} ({variant.ten_mau_sac}/{variant.kich_co}) chỉ còn {variant.so_luong_ton_kho}",
            )

        variant.so_luong_ton_kho -= qty
        price = variant.san_pham.gia_ban_niem_yet
        total += price * qty
        order_details.append(
            ChiTietDonHang(
                ma_bien_the=variant.ma_bien_the,
                ten_san_pham_luu_vet=variant.san_pham.ten_san_pham,
                thuoc_tinh_luu_vet=f"{variant.ten_mau_sac} - {variant.kich_co}",
                don_gia_luu_vet=price,
                so_luong_mua=qty,
            )
        )

    order_code = f"DH{datetime.now().strftime('%y%m%d')}{uuid.uuid4().hex[:6].upper()}"
    order = DonHang(
        ma_dinh_danh_don=order_code,
        ma_nguoi_dat=current_user.ma_nguoi_dung,
        tong_tien_thanh_toan=total,
        trang_thai_don_hang=TrangThaiDonHang.PENDING,
        phuong_thuc_thanh_toan=payload.phuong_thuc_thanh_toan,
        trang_thai_thanh_toan=TrangThaiThanhToan.UNPAID,
    )
    db.add(order)
    db.flush()

    for detail in order_details:
        detail.ma_don_hang = order.ma_don_hang
        db.add(detail)

    db.add(
        VanChuyen(
            ma_don_hang=order.ma_don_hang,
            ten_nguoi_nhan=payload.ten_nguoi_nhan.strip(),
            sdt_nguoi_nhan=payload.sdt_nguoi_nhan.strip(),
            dia_chi_giao_hang=payload.dia_chi_giao_hang.strip(),
        )
    )

    if from_cart and cart:
        db.query(ChiTietGioHang).filter(ChiTietGioHang.ma_gio_hang == cart.ma_gio_hang).delete()

    db.commit()
    loaded = _load_order(db, order.ma_don_hang)
    return _serialize_order(loaded)


@router.get("/orders/me", response_model=List[OrderResponse])
def my_orders(
    current_user: NguoiDung = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    orders = (
        db.query(DonHang)
        .options(
            joinedload(DonHang.nguoi_dung),
            joinedload(DonHang.chi_tiet_don_hangs),
            joinedload(DonHang.van_chuyen),
        )
        .filter(DonHang.ma_nguoi_dat == current_user.ma_nguoi_dung)
        .order_by(DonHang.ma_don_hang.desc())
        .all()
    )
    return [_serialize_order(o) for o in orders]


@router.get("/orders/{order_id}", response_model=OrderResponse)
def get_order_detail(
    order_id: int,
    current_user: NguoiDung = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = _load_order(db, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Không tìm thấy đơn hàng")
    is_admin = current_user.vai_tro in (VaiTro.ADMIN, VaiTro.STAFF)
    if order.ma_nguoi_dat != current_user.ma_nguoi_dung and not is_admin:
        raise HTTPException(status_code=403, detail="Bạn không có quyền xem đơn hàng này")
    return _serialize_order(order)


@router.post("/orders/{order_id}/pay", response_model=OrderResponse)
def pay_order(
    order_id: int,
    current_user: NguoiDung = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = _load_order(db, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Không tìm thấy đơn hàng")
    is_admin = current_user.vai_tro in (VaiTro.ADMIN, VaiTro.STAFF)
    if order.ma_nguoi_dat != current_user.ma_nguoi_dung and not is_admin:
        raise HTTPException(status_code=403, detail="Bạn không có quyền thanh toán đơn hàng này")
    if order.trang_thai_don_hang == TrangThaiDonHang.CANCELLED:
        raise HTTPException(status_code=400, detail="Không thể thanh toán đơn hàng đã hủy")
    if order.trang_thai_thanh_toan == TrangThaiThanhToan.PAID:
        return _serialize_order(order)

    # Mô phỏng xác nhận thanh toán thành công
    order.trang_thai_thanh_toan = TrangThaiThanhToan.PAID
    if order.trang_thai_don_hang == TrangThaiDonHang.PENDING:
        order.trang_thai_don_hang = TrangThaiDonHang.PROCESSING
    db.commit()
    db.refresh(order)
    return _serialize_order(_load_order(db, order_id))


@router.post("/orders/{order_id}/cancel", response_model=OrderResponse)
def cancel_order(
    order_id: int,
    current_user: NguoiDung = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = _load_order(db, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Không tìm thấy đơn hàng")
    is_admin = current_user.vai_tro in (VaiTro.ADMIN, VaiTro.STAFF)
    if order.ma_nguoi_dat != current_user.ma_nguoi_dung and not is_admin:
        raise HTTPException(status_code=403, detail="Bạn không có quyền hủy đơn hàng này")
    if order.trang_thai_don_hang == TrangThaiDonHang.CANCELLED:
        return _serialize_order(order)
    if not is_admin and order.trang_thai_don_hang != TrangThaiDonHang.PENDING:
        raise HTTPException(status_code=400, detail="Chỉ có thể hủy đơn khi đang chờ xử lý")

    _restore_stock(db, order)
    order.trang_thai_don_hang = TrangThaiDonHang.CANCELLED
    if order.trang_thai_thanh_toan == TrangThaiThanhToan.PAID:
        order.trang_thai_thanh_toan = TrangThaiThanhToan.REFUNDED
    db.commit()
    return _serialize_order(_load_order(db, order_id))


# ==========================================
# Admin: Quản lý Hóa đơn / Đơn hàng
# ==========================================
@router.get("/admin/orders", response_model=AdminOrderSummary)
def admin_list_orders(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    _: NguoiDung = Depends(require_admin),
):
    all_orders = (
        db.query(DonHang)
        .options(
            joinedload(DonHang.nguoi_dung),
            joinedload(DonHang.chi_tiet_don_hangs),
            joinedload(DonHang.van_chuyen),
        )
        .order_by(DonHang.ma_don_hang.desc())
        .all()
    )

    revenue = sum(
        float(o.tong_tien_thanh_toan)
        for o in all_orders
        if o.trang_thai_thanh_toan == TrangThaiThanhToan.PAID
        and o.trang_thai_don_hang != TrangThaiDonHang.CANCELLED
    )
    pending_count = sum(1 for o in all_orders if o.trang_thai_don_hang == TrangThaiDonHang.PENDING)
    completed_count = sum(1 for o in all_orders if o.trang_thai_don_hang == TrangThaiDonHang.COMPLETED)

    filtered = all_orders
    if status_filter and status_filter.upper() != "ALL":
        sf = status_filter.upper()
        filtered = [o for o in all_orders if o.trang_thai_don_hang.value == sf]

    return AdminOrderSummary(
        tong_don_hang=len(all_orders),
        doanh_thu_da_thanh_toan=revenue,
        don_cho_xu_ly=pending_count,
        don_hoan_thanh=completed_count,
        orders=[_serialize_order(o) for o in filtered],
    )


def _generate_tracking_code(carrier: Optional[str]) -> str:
    raw = "".join(ch for ch in (carrier or "").upper() if ch.isalnum())
    prefix = raw[:4] if raw else "VD"
    return f"{prefix}{datetime.now().strftime('%y%m%d')}{uuid.uuid4().hex[:6].upper()}"


@router.patch("/admin/orders/{order_id}", response_model=OrderResponse)
def admin_update_order(
    order_id: int,
    payload: AdminOrderUpdate,
    db: Session = Depends(get_db),
    _: NguoiDung = Depends(require_admin),
):
    order = _load_order(db, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Không tìm thấy đơn hàng")

    new_status = order.trang_thai_don_hang
    if payload.trang_thai_don_hang is not None:
        try:
            new_status = TrangThaiDonHang(payload.trang_thai_don_hang.upper())
        except ValueError:
            raise HTTPException(status_code=400, detail="Trạng thái đơn hàng không hợp lệ")

        old_status = order.trang_thai_don_hang
        if new_status == TrangThaiDonHang.CANCELLED and old_status != TrangThaiDonHang.CANCELLED:
            _restore_stock(db, order)
        order.trang_thai_don_hang = new_status

    if payload.trang_thai_thanh_toan is not None:
        try:
            order.trang_thai_thanh_toan = TrangThaiThanhToan(payload.trang_thai_thanh_toan.upper())
        except ValueError:
            raise HTTPException(status_code=400, detail="Trạng thái thanh toán không hợp lệ")

    if order.van_chuyen:
        if payload.ten_ben_van_chuyen is not None:
            order.van_chuyen.ten_ben_van_chuyen = payload.ten_ben_van_chuyen.strip() or None

        # Tự sinh mã vận đơn khi chuyển sang Đang giao / Hoàn thành hoặc khi đã chọn đơn vị vận chuyển
        should_generate = (
            not order.van_chuyen.ma_van_don
            and (
                new_status in (TrangThaiDonHang.SHIPPING, TrangThaiDonHang.COMPLETED)
                or bool(order.van_chuyen.ten_ben_van_chuyen)
            )
            and new_status != TrangThaiDonHang.CANCELLED
        )
        if should_generate:
            order.van_chuyen.ma_van_don = _generate_tracking_code(
                order.van_chuyen.ten_ben_van_chuyen
            )

        if new_status == TrangThaiDonHang.SHIPPING and not order.van_chuyen.thoi_gian_xuat_kho:
            order.van_chuyen.thoi_gian_xuat_kho = datetime.now()
        if new_status == TrangThaiDonHang.COMPLETED:
            if not order.van_chuyen.thoi_gian_xuat_kho:
                order.van_chuyen.thoi_gian_xuat_kho = datetime.now()
            if not order.van_chuyen.thoi_gian_giao_thanh_cong:
                order.van_chuyen.thoi_gian_giao_thanh_cong = datetime.now()

    db.commit()
    return _serialize_order(_load_order(db, order_id))
