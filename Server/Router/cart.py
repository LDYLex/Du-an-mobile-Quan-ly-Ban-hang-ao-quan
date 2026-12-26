from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from Connection.connection import get_db
from Model.model import BienTheSanPham, ChiTietGioHang, GioHang, NguoiDung, SanPham
from Router.auth import get_current_user
from schemas import CartItemAdd, CartItemResponse, CartItemUpdate, CartResponse

router = APIRouter(prefix="/api/cart", tags=["Cart"])


def get_or_create_cart(db: Session, user_id: int) -> GioHang:
    cart = db.query(GioHang).filter(GioHang.ma_nguoi_dung == user_id).first()
    if not cart:
        cart = GioHang(ma_nguoi_dung=user_id)
        db.add(cart)
        db.commit()
        db.refresh(cart)
    return cart


def _build_cart_response(db: Session, user_id: int) -> CartResponse:
    cart = get_or_create_cart(db, user_id)
    rows = (
        db.query(ChiTietGioHang)
        .options(
            joinedload(ChiTietGioHang.bien_the)
            .joinedload(BienTheSanPham.san_pham)
            .joinedload(SanPham.anh_san_phams)
        )
        .filter(ChiTietGioHang.ma_gio_hang == cart.ma_gio_hang)
        .order_by(ChiTietGioHang.ma_chi_tiet_gio_hang.desc())
        .all()
    )

    items = []
    total_qty = 0
    total_price = 0.0
    for r in rows:
        v = r.bien_the
        p = v.san_pham
        price = float(p.gia_ban_niem_yet)
        line_total = price * r.so_luong
        total_qty += r.so_luong
        total_price += line_total
        items.append(
            CartItemResponse(
                ma_chi_tiet_gio_hang=r.ma_chi_tiet_gio_hang,
                ma_bien_the=v.ma_bien_the,
                ma_san_pham=p.ma_san_pham,
                ten_san_pham=p.ten_san_pham,
                anh_dai_dien=p.anh_san_phams[0].duong_dan_anh if p.anh_san_phams else None,
                ten_mau_sac=v.ten_mau_sac,
                kich_co=v.kich_co,
                don_gia=price,
                so_luong=r.so_luong,
                so_luong_ton_kho=v.so_luong_ton_kho,
                thanh_tien=line_total,
            )
        )

    return CartResponse(items=items, tong_so_luong=total_qty, tong_tien=total_price)


@router.get("", response_model=CartResponse)
def get_cart(current_user: NguoiDung = Depends(get_current_user), db: Session = Depends(get_db)):
    return _build_cart_response(db, current_user.ma_nguoi_dung)


@router.post("/items", response_model=CartResponse)
def add_to_cart(
    payload: CartItemAdd,
    current_user: NguoiDung = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    variant = (
        db.query(BienTheSanPham)
        .options(joinedload(BienTheSanPham.san_pham))
        .filter(BienTheSanPham.ma_bien_the == payload.ma_bien_the)
        .first()
    )
    if not variant or not variant.san_pham.dang_ban:
        raise HTTPException(status_code=404, detail="Sản phẩm hoặc biến thể không tồn tại")

    cart = get_or_create_cart(db, current_user.ma_nguoi_dung)
    item = (
        db.query(ChiTietGioHang)
        .filter(
            ChiTietGioHang.ma_gio_hang == cart.ma_gio_hang,
            ChiTietGioHang.ma_bien_the == payload.ma_bien_the,
        )
        .first()
    )

    new_qty = payload.so_luong + (item.so_luong if item else 0)
    if new_qty > variant.so_luong_ton_kho:
        raise HTTPException(
            status_code=400,
            detail=f"Số lượng vượt quá tồn kho (còn {variant.so_luong_ton_kho})",
        )

    if item:
        item.so_luong = new_qty
    else:
        db.add(
            ChiTietGioHang(
                ma_gio_hang=cart.ma_gio_hang,
                ma_bien_the=payload.ma_bien_the,
                so_luong=payload.so_luong,
            )
        )
    db.commit()
    return _build_cart_response(db, current_user.ma_nguoi_dung)


@router.put("/items/{item_id}", response_model=CartResponse)
def update_cart_item(
    item_id: int,
    payload: CartItemUpdate,
    current_user: NguoiDung = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cart = get_or_create_cart(db, current_user.ma_nguoi_dung)
    item = (
        db.query(ChiTietGioHang)
        .options(joinedload(ChiTietGioHang.bien_the))
        .filter(
            ChiTietGioHang.ma_chi_tiet_gio_hang == item_id,
            ChiTietGioHang.ma_gio_hang == cart.ma_gio_hang,
        )
        .first()
    )
    if not item:
        raise HTTPException(status_code=404, detail="Không tìm thấy sản phẩm trong giỏ hàng")

    if payload.so_luong > item.bien_the.so_luong_ton_kho:
        raise HTTPException(
            status_code=400,
            detail=f"Số lượng vượt quá tồn kho (còn {item.bien_the.so_luong_ton_kho})",
        )

    item.so_luong = payload.so_luong
    db.commit()
    return _build_cart_response(db, current_user.ma_nguoi_dung)


@router.delete("/items/{item_id}", response_model=CartResponse)
def remove_cart_item(
    item_id: int,
    current_user: NguoiDung = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cart = get_or_create_cart(db, current_user.ma_nguoi_dung)
    item = (
        db.query(ChiTietGioHang)
        .filter(
            ChiTietGioHang.ma_chi_tiet_gio_hang == item_id,
            ChiTietGioHang.ma_gio_hang == cart.ma_gio_hang,
        )
        .first()
    )
    if not item:
        raise HTTPException(status_code=404, detail="Không tìm thấy sản phẩm trong giỏ hàng")
    db.delete(item)
    db.commit()
    return _build_cart_response(db, current_user.ma_nguoi_dung)


@router.delete("", response_model=CartResponse)
def clear_cart(current_user: NguoiDung = Depends(get_current_user), db: Session = Depends(get_db)):
    cart = get_or_create_cart(db, current_user.ma_nguoi_dung)
    db.query(ChiTietGioHang).filter(ChiTietGioHang.ma_gio_hang == cart.ma_gio_hang).delete()
    db.commit()
    return _build_cart_response(db, current_user.ma_nguoi_dung)
