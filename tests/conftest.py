"""Pytest fixtures for PYRION backend, pipeline, ML, and API tests."""

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Point tests to an isolated temporary SQLite DB and temp artifacts dir
TEST_DIR = Path(__file__).resolve().parent / ".tmp_test_runtime"
TEST_DIR.mkdir(parents=True, exist_ok=True)
TEST_DB = TEST_DIR / "test_pyrion.db"
if TEST_DB.exists():
    TEST_DB.unlink()
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"
os.environ["PYRION_DATA_DIR"] = str(TEST_DIR / "data")
os.environ["PYRION_MODEL_DIR"] = str(TEST_DIR / "models")
os.environ["PYRION_REPORTS_DIR"] = str(TEST_DIR / "reports")
os.environ["PYRION_ENV"] = "test"

from backend.app.core.config import get_settings

get_settings.cache_clear()

from backend.app.bootstrap import run_bootstrap  # noqa: E402
from backend.app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client() -> TestClient:
    run_bootstrap()
    with TestClient(app) as tc:
        yield tc
