"""Run the tests against their own database, never the one the site uses.

The test database is the configured one with "_test" appended (dolaba → dolaba_test). It is
created and migrated automatically on the first run. Tests refuse to start if the name
doesn't end in "_test", so they can't seed demo data into, or delete rows from, real data.
"""

import os

import psycopg
from sqlalchemy.engine import make_url

from app.core.config import Settings

_base = make_url(Settings().database_url)
_name = _base.database if (_base.database or "").endswith("_test") else f"{_base.database}_test"
TEST_URL = _base.set(database=_name)

if not (TEST_URL.database or "").endswith("_test"):  # pragma: no cover — safety net
    raise RuntimeError(f"Refusing to run tests on database '{TEST_URL.database}'")

# Must be set before anything imports app.db.session (the engine reads it once).
os.environ["DOLABA_DATABASE_URL"] = TEST_URL.render_as_string(hide_password=False)
# Migrations must hit the test database too, never a configured owner URL.
os.environ["DOLABA_MIGRATION_DATABASE_URL"] = ""
os.environ["DOLABA_SCHEDULER"] = "false"  # no background refresh thread during tests


def _ensure_test_database() -> None:
    admin = _base.set(drivername="postgresql", database="postgres")
    try:
        conn = psycopg.connect(admin.render_as_string(hide_password=False), autocommit=True)
    except psycopg.OperationalError:
        return  # PostgreSQL isn't running: database tests skip themselves
    with conn:
        exists = conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (_name,)).fetchone()
        if not exists:
            conn.execute(f'CREATE DATABASE "{_name}"')

    from alembic.config import Config

    from alembic import command

    cfg = Config(os.path.join(os.path.dirname(__file__), "..", "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(os.path.dirname(__file__), "..", "alembic"))
    command.upgrade(cfg, "head")


_ensure_test_database()

# Kept photo copies from test runs go to a temporary folder, not backend/media/indexed.
import tempfile  # noqa: E402
from pathlib import Path  # noqa: E402

from app.vision import indexer as _indexer  # noqa: E402

_indexer.KEEP_ROOT = Path(tempfile.mkdtemp(prefix="dolaba-test-media-"))


import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _fresh_rate_limits():
    """Every test starts with empty per-client limits (all test requests share one address)."""
    from app.api.v1 import image_search, outbound, style

    for limiter in (
        image_search.IMAGE_SEARCH_LIMIT,
        style.FIT_LIMIT,
        style.OUTFIT_LIMIT,
        outbound.CLICK_LIMIT,
    ):
        limiter.reset()
    yield
