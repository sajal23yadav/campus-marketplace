from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from .config import get_settings
from .db import engine
from .routes import auth, listings, offers


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    engine().dispose()


def create_app() -> FastAPI:
    app = FastAPI(title="Campus Marketplace", version="0.1.0", lifespan=lifespan,
                  description="Buy and sell second-hand things within one campus.")
    for module in (auth, listings, offers):
        app.include_router(module.router, prefix="/api")

    @app.get("/api/health", tags=["ops"])
    def health() -> dict:
        with engine().connect() as c:
            c.execute(text("SELECT 1"))
        return {"ok": True}

    media = get_settings().media_dir
    media.mkdir(parents=True, exist_ok=True)
    app.mount("/media", StaticFiles(directory=media), name="media")
    return app


app = create_app()
