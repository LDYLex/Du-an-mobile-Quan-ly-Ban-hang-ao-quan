import os
import ssl
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

import certifi
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

load_dotenv()


def _normalize_database_url(raw_url: str) -> str:
    url = raw_url.strip().strip('"').strip("'")
    for prefix in ("mysql://", "mysql+mysqldb://", "mysql+mysqlconnector://", "mysql+mariadbconnector://"):
        if url.lower().startswith(prefix):
            url = "mysql+pymysql://" + url[len(prefix) :]
            break

    # Bỏ các query param SSL không được pymysql hỗ trợ trực tiếp trong URL
    parsed = urlparse(url)
    if parsed.scheme.startswith("mysql") and parsed.query:
        filtered = [
            (k, v)
            for k, v in parse_qsl(parsed.query, keep_blank_values=True)
            if k.lower() not in {"ssl-mode", "ssl_mode", "ssl_verify_cert", "ssl_verify_identity", "ssl"}
        ]
        url = urlunparse(parsed._replace(query=urlencode(filtered)))
    return url


RAW_URL = os.getenv("DATABASE_URL") or os.getenv("url")
if not RAW_URL:
    raise ValueError(
        "Không tìm thấy biến môi trường DATABASE_URL (hoặc url). "
        "Hãy cấu hình trong Server/.env hoặc trên Render Environment Variables."
    )

DATABASE_URL = _normalize_database_url(RAW_URL)

engine_kwargs = {"pool_pre_ping": True}
connect_args = {}

if DATABASE_URL.startswith("sqlite"):
    connect_args["check_same_thread"] = False
else:
    engine_kwargs["pool_recycle"] = 300
    use_ssl_env = os.getenv("DB_SSL", "").lower()
    is_tidb = "tidbcloud.com" in DATABASE_URL.lower()
    if use_ssl_env in {"1", "true", "yes"} or (is_tidb and use_ssl_env not in {"0", "false", "no"}):
        ca_path = os.getenv("DB_SSL_CA") or certifi.where()
        ssl_context = ssl.create_default_context(cafile=ca_path)
        connect_args["ssl"] = ssl_context

eng = create_engine(DATABASE_URL, connect_args=connect_args, **engine_kwargs)


class Base(DeclarativeBase):
    pass


SessionLocal = sessionmaker(bind=eng, autoflush=False, autocommit=False)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
