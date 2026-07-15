import asyncio
from pathlib import Path

import pytest
import pytest_asyncio

from app.db.database import init_db, _DB_PATH


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(autouse=True)
async def setup_db():
    """Перед каждым тестом пересоздаём БД."""
    # Удаляем старый файл БД
    db_path = Path(_DB_PATH)
    if db_path.exists():
        db_path.unlink()
    await init_db()
    yield
