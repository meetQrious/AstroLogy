from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

import app.models  # noqa: F401
from app.api.routes import (
    auth,
    birth_profiles,
    health,
    horoscope,
    kundali,
    matches,
    panchang,
    places,
    tools,
)
from app.core.config import get_settings
from app.db.base import Base
from app.db.session import engine
from app.services.horoscope_cache_backend import shared_cache
from app.services.horoscope_warmer import horoscope_prewarmer

_PUBLIC_DIR = Path(__file__).resolve().parent.parent / "public"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Ensure DB tables exist, connect optional Redis, and start horoscope pre-warming."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    settings = get_settings()
    if settings.app_env.lower() != "test":
        await shared_cache.connect()
        if settings.horoscope_prewarm_enabled:
            horoscope_prewarmer.start()
    try:
        yield
    finally:
        await horoscope_prewarmer.stop()
        await shared_cache.close()


def create_app(public_dir: Optional[Path] = None) -> FastAPI:
    """Construct and configure the FastAPI application."""
    settings = get_settings()
    resolved_public_dir = public_dir or _PUBLIC_DIR

    application = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(health.router)
    application.include_router(auth.router)
    application.include_router(birth_profiles.router)
    application.include_router(places.router)
    application.include_router(kundali.router)
    application.include_router(matches.router)
    application.include_router(horoscope.router)
    application.include_router(panchang.router)
    application.include_router(tools.router)

    @application.get("/{full_path:path}", include_in_schema=False)
    async def serve_frontend(full_path: str) -> FileResponse:
        """Fallback to index.html for React Router."""
        if full_path == "api" or full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not Found")

        public_root = resolved_public_dir.resolve()
        file_path = (public_root / full_path).resolve()
        if file_path.is_file() and file_path.is_relative_to(public_root):
            return FileResponse(str(file_path))

        index_path = public_root / "index.html"
        if not index_path.is_file():
            raise HTTPException(status_code=404, detail="Not Found")
        return FileResponse(str(index_path))

    return application


app = create_app()
