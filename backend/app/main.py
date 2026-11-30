import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.api.admin import router as admin_router
from app.api.v1 import router as v1_router
from app.core.config import get_settings
from app.db.session import engine
from app.vision.embedder import get_embedder

settings = get_settings()
log = logging.getLogger(__name__)
MEDIA_DIR = Path(__file__).resolve().parents[1] / "media"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    from app.collectors.pipeline import fail_interrupted_jobs

    if settings.env == "production":
        with engine.connect() as conn:
            if conn.execute(
                text("SELECT rolsuper FROM pg_roles WHERE rolname = current_user")
            ).scalar():
                raise RuntimeError(
                    "The site is connected to PostgreSQL as a superuser. Use the wardrobe_app role "
                    "(deploy/postgres/create_roles.sql) in DOLABA_DATABASE_URL."
                )
    if (n := fail_interrupted_jobs()) > 0:
        log.warning("Marked %d interrupted import job(s) as failed", n)
    if settings.vision_preload:
        try:
            get_embedder()  # first load downloads the weights once, then reads from cache
        except Exception as exc:  # noqa: BLE001 — photo search is optional; the API must start
            log.warning("Image search disabled: %s", exc)
    if settings.scheduler:
        from app.services.sync import start_scheduler

        start_scheduler()  # nightly price & stock refresh (Admin → Prices & stock)
    yield


_dev = settings.env == "development"
app = FastAPI(
    title="Wardrobe API",
    version="0.1.0",
    description="Fashion discovery & product comparison — Egypt first.",
    lifespan=lifespan,
    # The interactive API docs map every endpoint: development only.
    docs_url="/docs" if _dev else None,
    redoc_url="/redoc" if _dev else None,
    openapi_url="/openapi.json" if _dev else None,
)


@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    if request.url.path.startswith("/api/v1/admin"):
        response.headers.setdefault("Cache-Control", "no-store")  # staff data never cached
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["*"],
)
app.include_router(v1_router)
app.include_router(admin_router)

MEDIA_DIR.mkdir(exist_ok=True)
app.mount("/media", StaticFiles(directory=MEDIA_DIR), name="media")


@app.get("/health", tags=["ops"])
def health() -> dict:
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"status": "ok", "env": settings.env}


def _migration_head() -> str | None:
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    root = Path(__file__).resolve().parents[1]
    cfg = Config(str(root / "alembic.ini"))
    cfg.set_main_option("script_location", str(root / "alembic"))
    return ScriptDirectory.from_config(cfg).get_current_head()


_HEAD = _migration_head()


@app.get("/ready", tags=["ops"])
def ready() -> JSONResponse:
    """For the process manager / load balancer: 200 only when the site can really serve.

    Fails (503) when the database is unreachable or its tables are behind the code
    (someone forgot `alembic upgrade head` after an update)."""
    checks: dict[str, str] = {}
    try:
        with engine.connect() as conn:
            current = conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
        checks["database"] = "ok"
        checks["migrations"] = "ok" if current == _HEAD else f"behind ({current} → {_HEAD})"
    except Exception:  # noqa: BLE001 — report, don't crash the probe
        checks["database"] = "unreachable"
    from app.vision import embedder as vision_embedder

    checks["image_search"] = "loaded" if vision_embedder._instance is not None else "not loaded"
    ok = checks.get("database") == "ok" and checks.get("migrations") == "ok"
    return JSONResponse(
        {"status": "ok" if ok else "not ready", "checks": checks}, status_code=200 if ok else 503
    )
