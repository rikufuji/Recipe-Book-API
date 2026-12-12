"""Shared pytest fixtures.

Every test gets a brand-new in-memory SQLite database, so tests are isolated
from each other and never touch the real recipes.db file.
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app


@pytest.fixture()
def client():
    # StaticPool keeps one shared connection so the in-memory DB survives
    # across the multiple sessions a single request/test may open.
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    # Not used as a context manager, so the startup hook (which would create
    # tables on the real database) is skipped.
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture()
def make_ingredient(client):
    """Factory: create an ingredient through the API and return its JSON."""

    def _make(name="Spaghetti", category="grains"):
        resp = client.post("/api/v1/ingredients", json={"name": name, "category": category})
        assert resp.status_code == 201, resp.text
        return resp.json()

    return _make


@pytest.fixture()
def make_recipe(client, make_ingredient):
    """Factory: create a recipe through the API and return its JSON.

    If no ingredient lines are given, one fresh ingredient (200 g) is created.
    """
    counter = {"n": 0}

    def _make(title="Spaghetti Aglio e Olio", servings=2, ingredients=None, **extra):
        if ingredients is None:
            counter["n"] += 1
            ing = make_ingredient(f"Test ingredient {counter['n']}")
            ingredients = [{"ingredient_id": ing["id"], "quantity": 200, "unit": "g"}]
        body = {"title": title, "servings": servings, "ingredients": ingredients, **extra}
        resp = client.post("/api/v1/recipes", json=body)
        assert resp.status_code == 201, resp.text
        return resp.json()

    return _make
