from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.db.database import init_db
from app.api.router import router


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


app = FastAPI(
    title="approval-service",
    description="Сервис согласования контента",
    version="0.1.0",
    lifespan=lifespan,
)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/ready")
async def ready():
    return {"status": "ready"}


app.include_router(router)
