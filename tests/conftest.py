import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_session
from app.main import app, get_openai_client
from app.models import Base
from tests.fakes import FakeOpenAI


def _test_database_url() -> str:
    """TEST_DATABASE_URL if set; otherwise your DATABASE_URL pointing at `sales_test`."""
    url = os.environ.get("TEST_DATABASE_URL")
    if url is None:
        real_url = make_url(get_settings().database_url.get_secret_value())
        url = real_url.set(database="sales_test").render_as_string(hide_password=False)
    # Safety net: tests delete data, so never run them against a non-test database.
    assert make_url(url).database.endswith("_test"), "Tests must use a *_test database"
    return url


@pytest.fixture(scope="session")
def engine():
    engine = create_engine(_test_database_url())
    with engine.begin() as connection:
        connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def clean_tables(engine):
    """Empty every table after the test, so the next one starts clean."""
    yield
    tables = ", ".join(table.name for table in Base.metadata.sorted_tables)
    with engine.begin() as connection:
        connection.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))


@pytest.fixture
def db(engine, clean_tables):
    """A database session for checking what the app saved."""
    with Session(engine) as session:
        yield session


@pytest.fixture
def fake_openai():
    return FakeOpenAI()


@pytest.fixture
def client(engine, fake_openai, clean_tables):
    def test_session():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_settings] = lambda: Settings(
        _env_file=None, openai_api_key="sk-test", database_url="postgresql://unused"
    )
    app.dependency_overrides[get_session] = test_session
    app.dependency_overrides[get_openai_client] = lambda: fake_openai

    yield TestClient(app)

    app.dependency_overrides.clear()
