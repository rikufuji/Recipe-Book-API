"""Unit tests for the /api/v1/ingredients endpoints."""

BASE = "/api/v1/ingredients"


# ---------- CREATE ----------

def test_create_ingredient_returns_201_and_body(client):
    resp = client.post(BASE, json={"name": "Garlic", "category": "produce"})
    assert resp.status_code == 201
    assert resp.json() == {"id": 1, "name": "Garlic", "category": "produce"}


def test_create_ingredient_defaults_category_to_other(client):
    resp = client.post(BASE, json={"name": "Mystery item"})
    assert resp.status_code == 201
    assert resp.json()["category"] == "other"


def test_create_ingredient_missing_name_returns_400_with_field_errors(client):
    resp = client.post(BASE, json={"category": "dairy"})
    assert resp.status_code == 400
    body = resp.json()
    assert body["detail"] == "Validation failed"
    assert body["errors"] == [{"location": "body", "field": "name", "message": "Field required"}]


def test_create_ingredient_invalid_category_returns_400(client):
    assert client.post(BASE, json={"name": "X", "category": "bogus"}).status_code == 400


def test_create_duplicate_ingredient_returns_409_ignoring_case(client, make_ingredient):
    make_ingredient("Garlic", "produce")
    resp = client.post(BASE, json={"name": "garlic"})
    assert resp.status_code == 409
    assert resp.json() == {"detail": "An ingredient named 'garlic' already exists"}


# ---------- READ ----------

def test_get_ingredient_by_id(client, make_ingredient):
    created = make_ingredient("Butter", "dairy")
    resp = client.get(f"{BASE}/{created['id']}")
    assert resp.status_code == 200
    assert resp.json()["name"] == "Butter"


def test_get_missing_ingredient_returns_404_with_message(client):
    resp = client.get(f"{BASE}/999")
    assert resp.status_code == 404
    assert resp.json() == {"detail": "Ingredient with id 999 not found"}


def test_list_ingredients_is_alphabetical_and_paginated(client, make_ingredient):
    for name in ("Carrot", "Apple", "Bread"):
        make_ingredient(name, "other")
    body = client.get(BASE, params={"limit": 2, "offset": 1}).json()
    assert body["total"] == 3
    assert body["limit"] == 2 and body["offset"] == 1
    assert [i["name"] for i in body["items"]] == ["Bread", "Carrot"]


def test_list_ingredients_filters_by_category_and_search(client, make_ingredient):
    make_ingredient("Milk", "dairy")
    make_ingredient("Cheddar", "dairy")
    make_ingredient("Rice", "grains")
    assert client.get(BASE, params={"category": "dairy"}).json()["total"] == 2
    assert client.get(BASE, params={"search": "ched"}).json()["total"] == 1


# ---------- UPDATE ----------

def test_update_ingredient_replaces_fields(client, make_ingredient):
    created = make_ingredient("Flour", "grains")
    resp = client.put(f"{BASE}/{created['id']}", json={"name": "Plain flour", "category": "pantry"})
    assert resp.status_code == 200
    assert resp.json()["name"] == "Plain flour"
    # Change persisted, not just echoed back.
    assert client.get(f"{BASE}/{created['id']}").json()["category"] == "pantry"


def test_update_ingredient_can_keep_its_own_name(client, make_ingredient):
    created = make_ingredient("Flour", "grains")
    resp = client.put(f"{BASE}/{created['id']}", json={"name": "Flour", "category": "pantry"})
    assert resp.status_code == 200


def test_update_ingredient_to_taken_name_returns_409(client, make_ingredient):
    make_ingredient("Salt", "spices")
    other = make_ingredient("Pepper", "spices")
    resp = client.put(f"{BASE}/{other['id']}", json={"name": "SALT"})
    assert resp.status_code == 409


def test_update_missing_ingredient_returns_404(client):
    assert client.put(f"{BASE}/999", json={"name": "Ghost"}).status_code == 404


# ---------- DELETE ----------

def test_delete_ingredient_returns_204_and_removes_it(client, make_ingredient):
    created = make_ingredient("Parsley", "produce")
    resp = client.delete(f"{BASE}/{created['id']}")
    assert resp.status_code == 204
    assert resp.content == b""
    assert client.get(f"{BASE}/{created['id']}").status_code == 404


def test_delete_missing_ingredient_returns_404(client):
    assert client.delete(f"{BASE}/999").status_code == 404


def test_delete_ingredient_used_by_recipe_returns_409(client, make_ingredient, make_recipe):
    garlic = make_ingredient("Garlic", "produce")
    make_recipe(ingredients=[{"ingredient_id": garlic["id"], "quantity": 2, "unit": "pcs"}])
    resp = client.delete(f"{BASE}/{garlic['id']}")
    assert resp.status_code == 409
    assert resp.json() == {
        "detail": f"Ingredient {garlic['id']} is used by 1 recipe(s) and cannot be deleted"
    }
