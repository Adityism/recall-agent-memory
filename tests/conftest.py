import asyncio
from fastapi.testclient import TestClient
import pytest
from app.admin import seed
from app.api import app
from app.storage import connect, migrate

KEY = "t" * 48


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("MEMORY_DB", str(tmp_path / "test.db"))
    monkeypatch.setenv("ALLOW_DEMO", "yes")
    db = connect()
    migrate(db)
    asyncio.run(seed(db, KEY))
    db.close()
    with TestClient(app, headers={"Authorization": "Bearer " + KEY}) as c:
        yield c
