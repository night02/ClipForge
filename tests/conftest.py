import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

# Isolate test env before importing app
os.environ.setdefault("CLIPFORGE_DATABASE_URL", f"sqlite:///{(ROOT / 'database' / 'test_clipforge.db').as_posix()}")
os.environ.setdefault("CLIPFORGE_STORAGE_DIR", str(ROOT / "storage_test"))
os.environ.setdefault("CLIPFORGE_DEBUG", "false")

from app.main import create_app  # noqa: E402
from app.db.session import Base, engine  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _setup_env():
    storage = ROOT / "storage_test"
    for sub in ["originals", "clips", "thumbnails", "audio", "projects", "temp"]:
        (storage / sub).mkdir(parents=True, exist_ok=True)
    yield


@pytest.fixture()
def client():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    app = create_app()
    with TestClient(app) as c:
        yield c
