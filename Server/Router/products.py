from decimal import Decimal
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from Connection.connection import get_db
from Model.model import (
    AnhSanPham,
    BienTheSanPham,
    ChiTietDonHang,
    DanhMuc,
    NguoiDung,
    SanPham,
)
from Router.auth import require_admin
from schemas import (
    BienTheResponse,
    DanhMucCreate,
    DanhMucResponse,
    SanPhamCreate,
    SanPhamResponse,
    SanPhamUpdate,
)

router = APIRouter(prefix="/api", tags=["Products"])


def _serialize_product(p: SanPham) -> SanPhamResponse:
    variants = [
        BienTheResponse(
            ma_bien_the=v.ma_bien_the,
            ten_mau_sac=v.ten_mau_sac,
            kich_co=v.kich_co,
            so_luong_ton_kho=v.so_luong_ton_kho,
        )
        for v in sorted(p.bien_thes, key=lambda x: x.ma_bien_the)
    ]
    return SanPhamResponse(
        ma_san_pham=p.ma_san_pham,
        ma_danh_muc=p.ma_danh_muc,
        ten_danh_muc=p.danh_muc.ten_danh_muc if p.danh_muc else None,
        ten_san_pham=p.ten_san_pham,
        gia_ban_niem_yet=float(p.gia_ban_niem_yet),
        mo_ta_chi_tiet=p.mo_ta_chi_tiet,
        dang_ban=bool(p.dang_ban),
        ngay_tao=p.ngay_tao,
        anh_urls=[img.duong_dan_anh for img in sorted(p.anh_san_phams, key=lambda x: x.ma_anh)],
        bien_thes=variants,
        tong_ton_kho=sum(v.so_luong_ton_kho for v in variants),
    )


# ==========================================
# Danh mục
# ==========================================
@router.get("/categories", response_model=List[DanhMucResponse])
def list_categories(db: Session = Depends(get_db)):
    return db.query(DanhMuc).order_by(DanhMuc.ma_danh_muc.asc()).all()


@router.post("/categories", response_model=DanhMucResponse, status_code=status.HTTP_201_CREATED)
def create_category(
    payload: DanhMucCreate,
    db: Session = Depends(get_db),
    _: NguoiDung = Depends(require_admin),
):
    if payload.ma_danh_muc_cha is not None:
        parent = db.query(DanhMuc).filter(DanhMuc.ma_danh_muc == payload.ma_danh_muc_cha).first()
        if not parent:
            raise HTTPException(status_code=400, detail="Danh mục cha không tồn tại")

    cat = DanhMuc(
        ten_danh_muc=payload.ten_danh_muc.strip(),
        anh_dai_dien=payload.anh_dai_dien.strip() if payload.anh_dai_dien else None,
        ma_danh_muc_cha=payload.ma_danh_muc_cha,
    )
    db.add(cat)
    db.commit()
    db.refresh(cat)
    return cat


@router.put("/categories/{category_id}", response_model=DanhMucResponse)
def update_category(
    category_id: int,
    payload: DanhMucCreate,
    db: Session = Depends(get_db),
    _: NguoiDung = Depends(require_admin),
):
    cat = db.query(DanhMuc).filter(DanhMuc.ma_danh_muc == category_id).first()
    if not cat:
        raise HTTPException(status_code=404, detail="Không tìm thấy danh mục")

    cat.ten_danh_muc = payload.ten_danh_muc.strip()
    if "anh_dai_dien" in payload.model_fields_set:
        cat.anh_dai_dien = payload.anh_dai_dien.strip() if payload.anh_dai_dien else None
    if "ma_danh_muc_cha" in payload.model_fields_set:
        if payload.ma_danh_muc_cha == category_id:
            raise HTTPException(status_code=400, detail="Danh mục không thể là cha của chính nó")
        if payload.ma_danh_muc_cha is not None:
            parent = db.query(DanhMuc).filter(DanhMuc.ma_danh_muc == payload.ma_danh_muc_cha).first()
            if not parent:
                raise HTTPException(status_code=400, detail="Danh mục cha không tồn tại")
        cat.ma_danh_muc_cha = payload.ma_danh_muc_cha

    db.commit()
    db.refresh(cat)
    return cat


@router.delete("/categories/{category_id}")
def delete_category(
    category_id: int,
    db: Session = Depends(get_db),
    _: NguoiDung = Depends(require_admin),
):
    cat = db.query(DanhMuc).filter(DanhMuc.ma_danh_muc == category_id).first()
    if not cat:
        raise HTTPException(status_code=404, detail="Không tìm thấy danh mục")
    has_products = db.query(SanPham).filter(SanPham.ma_danh_muc == category_id).first()
    if has_products:
        raise HTTPException(status_code=400, detail="Không thể xóa danh mục đang có sản phẩm")
    db.delete(cat)
    db.commit()
    return {"message": "Đã xóa danh mục"}


# ==========================================
# Sản phẩm
# ==========================================
@router.get("/products", response_model=List[SanPhamResponse])
def list_products(
    search: Optional[str] = Query(default=None),
    category_id: Optional[int] = Query(default=None),
    include_inactive: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    q = db.query(SanPham).options(
        joinedload(SanPham.danh_muc),
        joinedload(SanPham.anh_san_phams),
        joinedload(SanPham.bien_thes),
    )
    if not include_inactive:
        q = q.filter(SanPham.dang_ban == True)  # noqa: E712
    if category_id is not None:
        q = q.filter(SanPham.ma_danh_muc == category_id)
    if search:
        kw = f"%{search.strip()}%"
        q = q.filter(SanPham.ten_san_pham.ilike(kw))

    products = q.order_by(SanPham.ma_san_pham.desc()).all()
    return [_serialize_product(p) for p in products]


@router.get("/products/{product_id}", response_model=SanPhamResponse)
def get_product(product_id: int, db: Session = Depends(get_db)):
    p = (
        db.query(SanPham)
        .options(
            joinedload(SanPham.danh_muc),
            joinedload(SanPham.anh_san_phams),
            joinedload(SanPham.bien_thes),
        )
        .filter(SanPham.ma_san_pham == product_id)
        .first()
    )
    if not p:
        raise HTTPException(status_code=404, detail="Không tìm thấy sản phẩm")
    return _serialize_product(p)


@router.post("/products", response_model=SanPhamResponse, status_code=status.HTTP_201_CREATED)
def create_product(
    payload: SanPhamCreate,
    db: Session = Depends(get_db),
    _: NguoiDung = Depends(require_admin),
):
    cat = db.query(DanhMuc).filter(DanhMuc.ma_danh_muc == payload.ma_danh_muc).first()
    if not cat:
        raise HTTPException(status_code=400, detail="Danh mục không tồn tại")

    product = SanPham(
        ma_danh_muc=payload.ma_danh_muc,
        ten_san_pham=payload.ten_san_pham.strip(),
        gia_ban_niem_yet=Decimal(str(round(payload.gia_ban_niem_yet, 2))),
        mo_ta_chi_tiet=payload.mo_ta_chi_tiet.strip() if payload.mo_ta_chi_tiet else None,
        dang_ban=True,
    )
    db.add(product)
    db.flush()

    for url in payload.anh_urls:
        clean_url = url.strip()
        if clean_url:
            db.add(AnhSanPham(ma_san_pham=product.ma_san_pham, duong_dan_anh=clean_url))

    variants = payload.bien_thes
    if not variants:
        # Tạo biến thể mặc định để luôn đặt hàng được dù admin quên thêm size/màu
        db.add(
            BienTheSanPham(
                ma_san_pham=product.ma_san_pham,
                ten_mau_sac="Mặc định",
                kich_co="Free",
                so_luong_ton_kho=10,
            )
        )
    else:
        for v in variants:
            db.add(
                BienTheSanPham(
                    ma_san_pham=product.ma_san_pham,
                    ten_mau_sac=v.ten_mau_sac.strip(),
                    kich_co=v.kich_co.strip(),
                    so_luong_ton_kho=v.so_luong_ton_kho,
                )
            )

    db.commit()
    return get_product(product.ma_san_pham, db)


@router.put("/products/{product_id}", response_model=SanPhamResponse)
def update_product(
    product_id: int,
    payload: SanPhamUpdate,
    db: Session = Depends(get_db),
    _: NguoiDung = Depends(require_admin),
):
    product = (
        db.query(SanPham)
        .options(joinedload(SanPham.anh_san_phams), joinedload(SanPham.bien_thes))
        .filter(SanPham.ma_san_pham == product_id)
        .first()
    )
    if not product:
        raise HTTPException(status_code=404, detail="Không tìm thấy sản phẩm")

    if payload.ma_danh_muc is not None:
        cat = db.query(DanhMuc).filter(DanhMuc.ma_danh_muc == payload.ma_danh_muc).first()
        if not cat:
            raise HTTPException(status_code=400, detail="Danh mục không tồn tại")
        product.ma_danh_muc = payload.ma_danh_muc

    if payload.ten_san_pham is not None:
        product.ten_san_pham = payload.ten_san_pham.strip()
    if payload.gia_ban_niem_yet is not None:
        product.gia_ban_niem_yet = Decimal(str(round(payload.gia_ban_niem_yet, 2)))
    if payload.mo_ta_chi_tiet is not None:
        product.mo_ta_chi_tiet = payload.mo_ta_chi_tiet.strip()
    if payload.dang_ban is not None:
        product.dang_ban = payload.dang_ban

    if payload.anh_urls is not None:
        db.query(AnhSanPham).filter(AnhSanPham.ma_san_pham == product_id).delete()
        for url in payload.anh_urls:
            clean_url = url.strip()
            if clean_url:
                db.add(AnhSanPham(ma_san_pham=product_id, duong_dan_anh=clean_url))

    if payload.bien_thes is not None:
        existing_map = {v.ma_bien_the: v for v in product.bien_thes}
        kept_ids = set()
        for v_in in payload.bien_thes:
            if v_in.ma_bien_the and v_in.ma_bien_the in existing_map:
                existing = existing_map[v_in.ma_bien_the]
                existing.ten_mau_sac = v_in.ten_mau_sac.strip()
                existing.kich_co = v_in.kich_co.strip()
                existing.so_luong_ton_kho = v_in.so_luong_ton_kho
                kept_ids.add(existing.ma_bien_the)
            else:
                new_v = BienTheSanPham(
                    ma_san_pham=product_id,
                    ten_mau_sac=v_in.ten_mau_sac.strip(),
                    kich_co=v_in.kich_co.strip(),
                    so_luong_ton_kho=v_in.so_luong_ton_kho,
                )
                db.add(new_v)
                db.flush()
                kept_ids.add(new_v.ma_bien_the)

        for old_id, old_v in existing_map.items():
            if old_id not in kept_ids:
                used = db.query(ChiTietDonHang).filter(ChiTietDonHang.ma_bien_the == old_id).first()
                if used:
                    old_v.so_luong_ton_kho = 0
                else:
                    db.delete(old_v)

    db.commit()
    return get_product(product_id, db)


@router.delete("/products/{product_id}")
def delete_product(
    product_id: int,
    db: Session = Depends(get_db),
    _: NguoiDung = Depends(require_admin),
):
    product = (
        db.query(SanPham)
        .options(joinedload(SanPham.bien_thes))
        .filter(SanPham.ma_san_pham == product_id)
        .first()
    )
    if not product:
        raise HTTPException(status_code=404, detail="Không tìm thấy sản phẩm")

    variant_ids = [v.ma_bien_the for v in product.bien_thes]
    ordered = (
        db.query(ChiTietDonHang).filter(ChiTietDonHang.ma_bien_the.in_(variant_ids)).first()
        if variant_ids
        else None
    )
    if ordered:
        # Sản phẩm đã từng có trong hóa đơn -> ẩn sản phẩm để không hỏng lịch sử hóa đơn
        product.dang_ban = False
        db.commit()
        return {"message": "Sản phẩm đã có trong hóa đơn nên đã được ẩn khỏi cửa hàng", "soft_deleted": True}

    db.delete(product)
    db.commit()
    return {"message": "Đã xóa sản phẩm", "soft_deleted": False}
