from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.core.database import engine
from app.routers import auth, tracking
from app.routers.shipments import router as shipments_router, orders_router
from app.routers.references import (
    clients_router, routes_router, terminals_router,
    carriers_router, drivers_router, vehicles_router,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.connect() as conn:
        await conn.execute(text("SELECT 1"))
    print("✅ База данных подключена")
    yield
    await engine.dispose()
    print("🔌 Соединение с БД закрыто")


app = FastAPI(
    title="ST Expedition API",
    description="Веб-приложение для ООО СТ. Экспедирование.",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Основные роутеры
app.include_router(auth.router,        prefix="/api/auth",      tags=["Auth"])
app.include_router(shipments_router,   prefix="/api/shipments", tags=["Shipments"])
app.include_router(orders_router,      prefix="/api/orders",    tags=["Orders"])
app.include_router(tracking.router,    prefix="/api/track",     tags=["Tracking"])

# Справочники
app.include_router(clients_router,     prefix="/api/clients",   tags=["References"])
app.include_router(routes_router,      prefix="/api/routes",    tags=["References"])
app.include_router(terminals_router,   prefix="/api/terminals", tags=["References"])
app.include_router(carriers_router,    prefix="/api/carriers",  tags=["References"])
app.include_router(drivers_router,     prefix="/api/drivers",   tags=["References"])
app.include_router(vehicles_router,    prefix="/api/vehicles",  tags=["References"])


@app.get("/", tags=["Health"])
async def root():
    return {"status": "ok", "message": "ST Expedition API is running"}


@app.get("/health", tags=["Health"])
async def health_check():
    async with engine.connect() as conn:
        result = await conn.execute(text("SELECT version()"))
        db_version = result.scalar()
    return {"status": "ok", "database": "connected", "db_version": db_version}
