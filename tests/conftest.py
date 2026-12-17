import os
import secrets

import pytest

from backend.engine import Engine

os.environ.pop("OPENAI_API_KEY", None)
os.environ.update(
    VERITY_LOCAL="1",
    MAX_OPENAI_CALLS="0",
    RECORD_SECRET=secrets.token_hex(32),
    INTERNAL_SECRET=secrets.token_hex(32),
)


@pytest.fixture(scope="session")
def engine():
    return Engine()


@pytest.fixture(autouse=True)
def isolation(tmp_path, monkeypatch):
    monkeypatch.setenv("VERITY_STORE", str(tmp_path / "store"))
