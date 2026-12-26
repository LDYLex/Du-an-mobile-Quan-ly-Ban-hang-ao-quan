from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import Model.model  # noqa: F401 - bắt buộc import để SQLAlchemy đăng ký toàn bộ bảng trước create_all
from Connection.connection import Base, eng
from Router import auth, cart, orders, products, uploads
from seed import seed_initial_data


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=eng)
    seed_initial_data()
    yield


app = FastAPI(
    title="Shop Áo Quần API",
    version="1.0.0",
    description="API backend bán áo quần online (FastAPI + SQLAlchemy + MySQL TiDB Cloud)",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(products.router)
app.include_router(cart.router)
app.include_router(orders.router)
app.include_router(uploads.router)


@app.get("/")
def root():
    return {"status": "ok", "service": "shop-ao-quan-api", "docs": "/docs"}


@app.get("/health")
def health():
    return {"status": "healthy"}
