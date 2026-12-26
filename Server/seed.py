import os
from decimal import Decimal

from Connection.connection import SessionLocal
from Model.model import (
    AnhSanPham,
    BienTheSanPham,
    DanhMuc,
    GioHang,
    NguoiDung,
    SanPham,
    VaiTro,
)
from Router.auth import hash_password


def seed_initial_data():
    db = SessionLocal()
    try:
        # 1. Tạo tài khoản Admin mặc định nếu chưa có
        admin_email = os.getenv("ADMIN_EMAIL", "admin@shop.com").strip().lower()
        admin_password = os.getenv("ADMIN_PASSWORD", "Admin@123")
        if not db.query(NguoiDung).filter(NguoiDung.email == admin_email).first():
            admin = NguoiDung(
                email=admin_email,
                so_dien_thoai="0900000001",
                mat_khau_ma_hoa=hash_password(admin_password),
                ho_va_ten="Chủ Shop (Admin)",
                vai_tro=VaiTro.ADMIN,
            )
            db.add(admin)
            db.flush()
            db.add(GioHang(ma_nguoi_dung=admin.ma_nguoi_dung))

        if os.getenv("SEED_DEMO_DATA", "true").lower() in {"0", "false", "no"}:
            db.commit()
            return

        # 2. Tạo tài khoản khách hàng mẫu nếu chưa có
        demo_customer_email = "khach@shop.com"
        if not db.query(NguoiDung).filter(NguoiDung.email == demo_customer_email).first():
            customer = NguoiDung(
                email=demo_customer_email,
                so_dien_thoai="0900000002",
                mat_khau_ma_hoa=hash_password("Khach@123"),
                ho_va_ten="Khách Hàng Demo",
                vai_tro=VaiTro.CUSTOMER,
            )
            db.add(customer)
            db.flush()
            db.add(GioHang(ma_nguoi_dung=customer.ma_nguoi_dung))

        # 3. Tạo danh mục và sản phẩm mẫu nếu DB đang trống
        if db.query(DanhMuc).count() == 0:
            cat_ao_phong = DanhMuc(ten_danh_muc="Áo phông")
            cat_so_mi = DanhMuc(ten_danh_muc="Áo sơ mi")
            cat_ao_khoac = DanhMuc(ten_danh_muc="Áo khoác")
            cat_quan = DanhMuc(ten_danh_muc="Quần")
            db.add_all([cat_ao_phong, cat_so_mi, cat_ao_khoac, cat_quan])
            db.flush()

            sample_products = [
                {
                    "cat": cat_ao_phong.ma_danh_muc,
                    "name": "Áo phông Cotton Oversize",
                    "price": Decimal("199000"),
                    "desc": "Chất liệu cotton 100% thấm hút mồ hôi, form rộng thoải mái đi học và đi chơi.",
                    "img": "https://images.unsplash.com/photo-1521572163474-6864f9cf17ab?w=600",
                    "variants": [("Trắng", "M", 25), ("Trắng", "L", 20), ("Đen", "M", 30), ("Đen", "L", 15)],
                },
                {
                    "cat": cat_ao_phong.ma_danh_muc,
                    "name": "Áo thun Polo Classic",
                    "price": Decimal("259000"),
                    "desc": "Áo polo cổ bẻ lịch sự, vải cá sấu co giãn nhẹ, phù hợp đi làm hoặc dạo phố.",
                    "img": "https://images.unsplash.com/photo-1586363104862-3a5e2ab60d99?w=600",
                    "variants": [("Xanh Navy", "M", 18), ("Xanh Navy", "L", 12), ("Be", "L", 15)],
                },
                {
                    "cat": cat_so_mi.ma_danh_muc,
                    "name": "Áo sơ mi Oxford Dài Tay",
                    "price": Decimal("329000"),
                    "desc": "Vải Oxford đứng form, ít nhăn, phong cách tối giản thanh lịch.",
                    "img": "https://images.unsplash.com/photo-1596755094514-f87e34085b2c?w=600",
                    "variants": [("Trắng", "M", 12), ("Trắng", "L", 16), ("Xanh nhạt", "M", 10)],
                },
                {
                    "cat": cat_ao_khoac.ma_danh_muc,
                    "name": "Áo khoác Hoodie Nỉ Bông",
                    "price": Decimal("389000"),
                    "desc": "Hoodie nỉ dày dặn giữ ấm tốt, có túi kangaroo tiện lợi.",
                    "img": "https://images.unsplash.com/photo-1556821840-3a63f95609a7?w=600",
                    "variants": [("Xám", "M", 14), ("Xám", "L", 20), ("Đen", "XL", 10)],
                },
                {
                    "cat": cat_quan.ma_danh_muc,
                    "name": "Quần Jean Slim Fit",
                    "price": Decimal("449000"),
                    "desc": "Jean co giãn nhẹ, bền màu, dễ phối với áo phông và sơ mi.",
                    "img": "https://images.unsplash.com/photo-1542272604-787c3835535d?w=600",
                    "variants": [("Xanh đậm", "29", 15), ("Xanh đậm", "30", 20), ("Đen", "31", 12)],
                },
                {
                    "cat": cat_quan.ma_danh_muc,
                    "name": "Quần Tây Ống Đứng",
                    "price": Decimal("399000"),
                    "desc": "Chất vải tuyết mưa mềm mịn, tôn dáng công sở hiện đại.",
                    "img": "https://images.unsplash.com/photo-1624378439575-d8705ad7ae80?w=600",
                    "variants": [("Đen", "30", 18), ("Đen", "32", 14), ("Ghi", "31", 10)],
                },
            ]

            for item in sample_products:
                p = SanPham(
                    ma_danh_muc=item["cat"],
                    ten_san_pham=item["name"],
                    gia_ban_niem_yet=item["price"],
                    mo_ta_chi_tiet=item["desc"],
                    dang_ban=True,
                )
                db.add(p)
                db.flush()
                db.add(AnhSanPham(ma_san_pham=p.ma_san_pham, duong_dan_anh=item["img"]))
                for color, size, qty in item["variants"]:
                    db.add(
                        BienTheSanPham(
                            ma_san_pham=p.ma_san_pham,
                            ten_mau_sac=color,
                            kich_co=size,
                            so_luong_ton_kho=qty,
                        )
                    )

        db.commit()
    except Exception as e:
        db.rollback()
        print(f"[SEED WARNING] Không thể tạo dữ liệu mẫu: {e}")
    finally:
        db.close()
