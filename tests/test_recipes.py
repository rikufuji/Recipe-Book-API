"""Unit tests for the /api/v1/recipes endpoints (the primary resource)."""

BASE = "/api/v1/recipes"


def line(ingredient, quantity=1, unit="pcs"):
    """Build one ingredient line for a recipe request body."""
    return {"ingredient_id": ingredient["id"], "quantity": quantity, "unit": unit}


# ---------- CREATE ----------

def test_create_recipe_returns_201_with_ingredient_names(client, make_ingredient):
    pasta = make_ingredient("Spaghetti", "grains")
    garlic = make_ingredient("Garlic", "produce")
    body = {
        "title": "Spaghetti Aglio e Olio",
        "description": "Fast pantry pasta.",
        "prep_minutes": 10,
        "cook_minutes": 15,
        "servings": 2,
        "difficulty": "easy",
        "ingredients": [line(pasta, 200, "g"), line(garlic, 3, "cloves")],
    }
    resp = client.post(BASE, json=body)
    assert resp.status_code == 201
    data = resp.json()
    assert data["id"] == 1
    assert data["title"] == "Spaghetti Aglio e Olio"
    assert data["ingredients"] == [
        {"ingredient_id": pasta["id"], "name": "Spaghetti", "quantity": 200.0, "unit": "g"},
        {"ingredient_id": garlic["id"], "name": "Garlic", "quantity": 3.0, "unit": "cloves"},
    ]
    assert data["created_at"].endswith(("Z", "+00:00"))  # timestamps carry the UTC zone


def test_create_recipe_only_title_uses_defaults(client):
    resp = client.post(BASE, json={"title": "Toast"})
    assert resp.status_code == 201
    data = resp.json()
    assert data["servings"] == 2
    assert data["difficulty"] == "easy"
    assert data["ingredients"] == []
    assert data["description"] is None


def test_create_recipe_missing_title_returns_400_with_field_errors(client):
    resp = client.post(BASE, json={"servings": 2})
    assert resp.status_code == 400
    assert resp.json() == {
        "detail": "Validation failed",
        "errors": [{"location": "body", "field": "title", "message": "Field required"}],
    }


def test_create_recipe_with_unknown_ingredient_returns_400(client):
    body = {"title": "Ghost stew", "ingredients": [{"ingredient_id": 42, "quantity": 1, "unit": "pcs"}]}
    resp = client.post(BASE, json=body)
    assert resp.status_code == 400
    assert resp.json() == {"detail": "Ingredient id(s) not found: 42"}
    assert client.get(BASE).json()["total"] == 0  # nothing was saved


def test_create_recipe_with_duplicate_ingredient_returns_400(client, make_ingredient):
    egg = make_ingredient("Egg", "dairy")
    body = {"title": "Eggs", "ingredients": [line(egg), line(egg, 2)]}
    resp = client.post(BASE, json=body)
    assert resp.status_code == 400
    assert resp.json()["errors"][0]["field"] == "ingredients"


def test_create_recipe_with_bad_quantity_returns_400(client, make_ingredient):
    egg = make_ingredient("Egg", "dairy")
    resp = client.post(BASE, json={"title": "Eggs", "ingredients": [line(egg, 0)]})
    assert resp.status_code == 400
    assert resp.json()["errors"][0]["field"] == "ingredients.0.quantity"


def test_create_recipe_with_invalid_servings_or_difficulty_returns_400(client):
    assert client.post(BASE, json={"title": "X", "servings": 0}).status_code == 400
    assert client.post(BASE, json={"title": "X", "difficulty": "impossible"}).status_code == 400


# ---------- READ ----------

def test_get_recipe_by_id(client, make_recipe):
    created = make_recipe("Pancakes")
    resp = client.get(f"{BASE}/{created['id']}")
    assert resp.status_code == 200
    assert resp.json()["title"] == "Pancakes"
    assert len(resp.json()["ingredients"]) == 1


def test_get_missing_recipe_returns_404_with_message(client):
    resp = client.get(f"{BASE}/999")
    assert resp.status_code == 404
    assert resp.json() == {"detail": "Recipe with id 999 not found"}


def test_list_recipes_returns_paginated_shape(client, make_recipe):
    for title in ("A", "B", "C"):
        make_recipe(title)
    body = client.get(BASE, params={"limit": 2, "offset": 1}).json()
    assert body["total"] == 3
    assert body["limit"] == 2 and body["offset"] == 1
    assert [r["title"] for r in body["items"]] == ["B", "C"]


def test_list_recipes_filters(client, make_ingredient, make_recipe):
    tomato = make_ingredient("Tomato", "produce")
    make_recipe("Tomato Soup", ingredients=[line(tomato)], prep_minutes=10, cook_minutes=20)
    make_recipe("Tomato Salad", ingredients=[line(tomato)], prep_minutes=10)
    make_recipe("Beef Wellington", difficulty="hard", prep_minutes=60, cook_minutes=60)

    assert client.get(BASE, params={"difficulty": "hard"}).json()["total"] == 1
    assert client.get(BASE, params={"search": "tomato"}).json()["total"] == 2
    assert client.get(BASE, params={"ingredient_id": tomato["id"]}).json()["total"] == 2
    assert client.get(BASE, params={"max_minutes": 30}).json()["total"] == 2
    assert client.get(BASE, params={"max_minutes": 15}).json()["total"] == 1


def test_list_recipes_search_treats_percent_as_literal_text(client, make_recipe):
    make_recipe("100% Orange Juice")
    make_recipe("Soup")
    assert client.get(BASE, params={"search": "%"}).json()["total"] == 1


def test_list_recipes_invalid_difficulty_returns_400(client):
    assert client.get(BASE, params={"difficulty": "bogus"}).status_code == 400


# ---------- UPDATE ----------

def test_update_recipe_replaces_fields_and_ingredient_lines(client, make_ingredient, make_recipe):
    flour = make_ingredient("Flour", "pantry")
    milk = make_ingredient("Milk", "dairy")
    created = make_recipe("Pancakes", ingredients=[line(flour, 100, "g"), line(milk, 200, "ml")])

    # Keep flour (new amount), drop milk, change the title.
    new_body = {"title": "Fluffy Pancakes", "servings": 4, "ingredients": [line(flour, 250, "g")]}
    resp = client.put(f"{BASE}/{created['id']}", json=new_body)
    assert resp.status_code == 200
    assert resp.json()["title"] == "Fluffy Pancakes"

    # Change persisted, not just echoed back.
    fetched = client.get(f"{BASE}/{created['id']}").json()
    assert fetched["servings"] == 4
    assert fetched["ingredients"] == [
        {"ingredient_id": flour["id"], "name": "Flour", "quantity": 250.0, "unit": "g"}
    ]
    # Milk is no longer used, so it can now be deleted.
    assert client.delete(f"/api/v1/ingredients/{milk['id']}").status_code == 204


def test_update_missing_recipe_returns_404(client):
    assert client.put(f"{BASE}/999", json={"title": "Ghost"}).status_code == 404


def test_update_recipe_with_invalid_body_returns_400(client, make_recipe):
    created = make_recipe("Pancakes")
    resp = client.put(f"{BASE}/{created['id']}", json={"title": ""})
    assert resp.status_code == 400


def test_update_recipe_with_unknown_ingredient_changes_nothing(client, make_recipe):
    created = make_recipe("Pancakes")
    bad = {"title": "Renamed", "ingredients": [{"ingredient_id": 99, "quantity": 1, "unit": "g"}]}
    assert client.put(f"{BASE}/{created['id']}", json=bad).status_code == 400
    assert client.get(f"{BASE}/{created['id']}").json()["title"] == "Pancakes"


# ---------- DELETE ----------

def test_delete_recipe_returns_204_and_frees_its_ingredients(client, make_ingredient, make_recipe):
    salt = make_ingredient("Salt", "spices")
    created = make_recipe("Brine", ingredients=[line(salt, 1, "tsp")])
    resp = client.delete(f"{BASE}/{created['id']}")
    assert resp.status_code == 204
    assert resp.content == b""
    assert client.get(f"{BASE}/{created['id']}").status_code == 404
    # Its ingredient line was removed too, so the ingredient is deletable now.
    assert client.delete(f"/api/v1/ingredients/{salt['id']}").status_code == 204


def test_delete_missing_recipe_returns_404(client):
    assert client.delete(f"{BASE}/999").status_code == 404


def test_delete_recipe_in_meal_plan_returns_409(client, make_recipe):
    recipe = make_recipe("Lasagna")
    client.post(
        "/api/v1/meal-plans",
        json={"date": "2026-12-01", "meal_type": "dinner", "recipe_id": recipe["id"]},
    )
    resp = client.delete(f"{BASE}/{recipe['id']}")
    assert resp.status_code == 409
    assert resp.json() == {
        "detail": f"Recipe {recipe['id']} is used in 1 meal plan(s) and cannot be deleted"
    }
