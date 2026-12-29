import atexit
import os
import tempfile
import uuid
from pathlib import Path
from urllib.parse import urlsplit

postgres_test_url = os.environ.get("PHASE3_POSTGRES_TEST_URL")
test_database_path = None
if postgres_test_url:
    parsed_url = urlsplit(postgres_test_url)
    if (
        parsed_url.scheme not in {"postgresql", "postgresql+psycopg"}
        or parsed_url.hostname not in {"127.0.0.1", "localhost", "::1"}
        or not parsed_url.path.lstrip("/").startswith("expiry_phase3_test_")
    ):
        raise RuntimeError(
            "PHASE3_POSTGRES_TEST_URL must target a local expiry_phase3_test_* database"
        )
    os.environ["DATABASE_URL"] = postgres_test_url
else:
    test_database_path = (
        Path(tempfile.gettempdir()) / f"expiry-tests-{uuid.uuid4().hex}.db"
    )
    os.environ["DATABASE_URL"] = f"sqlite:///{test_database_path.as_posix()}"

os.environ["JWT_SECRET"] = "test-secret"
os.environ["APP_ENV"] = "test"
os.environ["AUTH_COOKIE_SECURE"] = "false"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.database import Base, engine  # noqa: E402
from app.core.rate_limit import limiter  # noqa: E402
from app.main import app  # noqa: E402

if test_database_path is not None:

    def remove_temporary_database() -> None:
        engine.dispose()
        try:
            test_database_path.unlink()
        except FileNotFoundError:
            pass

    atexit.register(remove_temporary_database)


@pytest.fixture(autouse=True)
def reset_database():
    limiter.reset()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)
    limiter.reset()


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client

