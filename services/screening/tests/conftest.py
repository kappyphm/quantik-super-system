import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# Point the app at a throwaway SQLite DB before app modules import Settings.
_TMP = tempfile.mkdtemp(prefix="quantik-screening-tests-")
os.environ.setdefault("QUANTIK_DATABASE_URL", f"sqlite:///{_TMP}/screening-test.db")
os.environ.setdefault("QUANTIK_INTERNAL_TOKEN", "test-internal-token")
os.environ.setdefault("QUANTIK_ENVIRONMENT", "development")
os.environ.setdefault("QUANTIK_IDENTITY_URL", "")

import pytest  # noqa: E402

from app.db import get_engine, init_db, reset_engine  # noqa: E402
from app.models import Base  # noqa: E402


@pytest.fixture(autouse=True)
def fresh_db():
    reset_engine()
    Base.metadata.drop_all(bind=get_engine())
    init_db()
    yield
    reset_engine()
