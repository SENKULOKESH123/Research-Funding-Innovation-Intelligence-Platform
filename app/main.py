"""FastAPI application: twelve modules, JWT auth with role based access control."""

import importlib
import importlib.util
import pathlib

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api import __path__ as api_path
from app.core.config import CORS_ORIGINS, SEED_ON_START
from app.core.database import Base, engine
from app.core.security import require_role  # re-exported for tests
import app.models  # noqa: F401  (ensures models are registered)

MODULE_PREFIXES = (
    "auth", "profile", "funding", "trends", "patents",
    "technology", "scoring", "commercial", "dashboard", "notifications",
    "reports", "catalogue",
)


def create_app() -> FastAPI:
    application = FastAPI(
        title="Research Funding and Innovation Intelligence Platform",
        description=(
            "Research profiles, funding discovery, trend intelligence, patent landscape, "
            "technology intelligence, innovation scoring, commercialization routes, "
            "role dashboards, alerts and report export."
        ),
        version="1.0.0",
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=CORS_ORIGINS or ["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    Base.metadata.create_all(bind=engine)

    modules = sorted(
        name for name in MODULE_PREFIXES
        if importlib.util.find_spec("app.api." + name) is not None
    )
    for name in modules:
        application.include_router(importlib.import_module("app.api." + name).router)

    @application.get("/api/health")
    def health():
        return {"status": "ok", "modules": len(modules), "module_names": modules}

    frontend_dir = pathlib.Path(__file__).resolve().parent.parent / "frontend"
    if (frontend_dir / "index.html").exists():
        application.mount("/static", StaticFiles(directory=str(frontend_dir)), name="static")

        @application.get("/")
        def index():
            return FileResponse(str(frontend_dir / "index.html"))

    if SEED_ON_START:
        from app.seed import seed_if_empty
        seed_if_empty()

    return application


app = create_app()
