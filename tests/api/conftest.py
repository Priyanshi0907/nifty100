import sys
from pathlib import Path

import pytest

SRC_API = Path(__file__).resolve().parents[2] / "src" / "api"
if str(SRC_API) not in sys.path:
    sys.path.insert(0, str(SRC_API))


@pytest.fixture(scope="session")
def client():
    from fastapi.testclient import TestClient
    from main import app

    return TestClient(app)
