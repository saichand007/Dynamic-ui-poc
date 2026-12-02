import os
import tempfile

# Point the app at a throwaway database BEFORE it is imported.
_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["SEED"] = "0"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db import Base, SessionLocal, engine  # noqa: E402
from app.llm import get_llm  # noqa: E402
from app.main import app  # noqa: E402
from app.seed import seed  # noqa: E402


@pytest.fixture()
def client():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed(db)
    app.dependency_overrides.pop(get_llm, None)
    yield TestClient(app)
    app.dependency_overrides.clear()


class FakeLLM:
    """Returns queued answers and records what it was asked."""
    name = "fake"

    def __init__(self, *answers):
        self.answers = list(answers)
        self.calls = []

    def generate_json(self, system, messages, schema, tool_name):
        self.calls.append({"system": system, "messages": list(messages), "schema": schema})
        return self.answers.pop(0)


@pytest.fixture()
def use_llm():
    def install(llm):
        app.dependency_overrides[get_llm] = lambda: llm
        return llm
    return install
