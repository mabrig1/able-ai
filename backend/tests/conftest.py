import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


@pytest.fixture()
def fresh_db(tmp_path, monkeypatch):
    monkeypatch.setenv("ACCESSUA_DB_PATH", str(tmp_path / "test.db"))
    from backend.database import init_db

    init_db()
    yield tmp_path / "test.db"


@pytest.fixture()
def client(fresh_db):
    from fastapi.testclient import TestClient

    from backend.main import app

    with TestClient(app) as c:
        yield c
