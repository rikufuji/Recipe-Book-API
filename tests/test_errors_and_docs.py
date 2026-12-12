"""Cross-cutting tests: error format everywhere, and the OpenAPI contract."""
import json
from pathlib import Path

from app.main import app

SPEC_FILE = Path(__file__).resolve().parent.parent / "docs" / "openapi.json"
HTTP_METHODS = {"get", "post", "put", "delete"}


# ---------- error handling ----------

def test_malformed_json_returns_400(client):
    resp = client.post(
        "/api/v1/recipes", content="{bad json", headers={"content-type": "application/json"}
    )
    assert resp.status_code == 400
    assert resp.json() == {
        "detail": "Validation failed",
        "errors": [{"location": "body", "field": "body", "message": "Request body is not valid JSON"}],
    }


def test_non_integer_id_in_path_returns_400(client):
    resp = client.get("/api/v1/recipes/abc")
    assert resp.status_code == 400
    assert resp.json()["errors"][0]["location"] == "path"
    assert resp.json()["errors"][0]["field"] == "recipe_id"


def test_out_of_range_page_size_returns_400(client):
    assert client.get("/api/v1/recipes", params={"limit": 0}).status_code == 400
    assert client.get("/api/v1/recipes", params={"limit": 101}).status_code == 400
    assert client.get("/api/v1/recipes", params={"offset": -1}).status_code == 400


def test_unknown_url_returns_404_and_wrong_method_returns_405(client):
    assert client.get("/api/v1/cookbooks").status_code == 404
    assert client.delete("/api/v1/recipes").status_code == 405


# ---------- OpenAPI contract ----------

def test_committed_openapi_file_matches_the_code():
    live = json.loads(json.dumps(app.openapi()))
    committed = json.loads(SPEC_FILE.read_text(encoding="utf-8"))
    assert committed == live, "docs/openapi.json is stale - run: python scripts/export_openapi.py"


def test_spec_lists_every_endpoint_and_method():
    paths = app.openapi()["paths"]
    expected = {
        "/api/v1/recipes": {"get", "post"},
        "/api/v1/recipes/{recipe_id}": {"get", "put", "delete"},
        "/api/v1/ingredients": {"get", "post"},
        "/api/v1/ingredients/{ingredient_id}": {"get", "put", "delete"},
        "/api/v1/meal-plans": {"get", "post"},
        "/api/v1/meal-plans/shopping-list": {"get"},
        "/api/v1/meal-plans/{plan_id}": {"get", "put", "delete"},
    }
    assert {path: set(ops) & HTTP_METHODS for path, ops in paths.items()} == expected


def test_spec_documents_errors_with_400_instead_of_422():
    for path, operations in app.openapi()["paths"].items():
        for method, operation in operations.items():
            codes = set(operation["responses"])
            assert "422" not in codes, f"{method.upper()} {path} still documents 422"
            assert "400" in codes, f"{method.upper()} {path} does not document 400"
            if "{" in path:
                assert "404" in codes, f"{method.upper()} {path} does not document 404"


def test_health_endpoint_reports_ok(client):
    """Integration test: the endpoint the CD pipeline polls after deploying."""
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"
