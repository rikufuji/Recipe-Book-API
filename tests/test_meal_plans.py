"""Unit tests for the /api/v1/meal-plans endpoints and the shopping list."""

BASE = "/api/v1/meal-plans"


def plan_body(recipe, date="2026-12-01", meal_type="dinner", **extra):
    """Build a valid POST body for a meal plan entry."""
    return {"date": date, "meal_type": meal_type, "recipe_id": recipe["id"], **extra}


# ---------- CREATE ----------

def test_create_meal_plan_returns_201_and_defaults_servings(client, make_recipe):
    recipe = make_recipe("Lasagna", servings=6)
    resp = client.post(BASE, json=plan_body(recipe, notes="Sunday lunch"))
    assert resp.status_code == 201
    data = resp.json()
    assert data["id"] == 1
    assert data["recipe_title"] == "Lasagna"
    assert data["servings"] == 6  # copied from the recipe
    assert data["date"] == "2026-12-01"
    assert data["notes"] == "Sunday lunch"


def test_create_meal_plan_with_explicit_servings(client, make_recipe):
    recipe = make_recipe(servings=2)
    resp = client.post(BASE, json=plan_body(recipe, servings=8))
    assert resp.json()["servings"] == 8


def test_create_meal_plan_unknown_recipe_returns_400(client):
    resp = client.post(BASE, json={"date": "2026-12-01", "meal_type": "lunch", "recipe_id": 77})
    assert resp.status_code == 400
    assert resp.json() == {"detail": "Recipe with id 77 does not exist"}


def test_create_meal_plan_invalid_fields_return_400(client, make_recipe):
    recipe = make_recipe()
    assert client.post(BASE, json=plan_body(recipe, meal_type="brunch")).status_code == 400
    assert client.post(BASE, json=plan_body(recipe, date="tomorrow")).status_code == 400
    resp = client.post(BASE, json={"meal_type": "lunch"})
    fields = {e["field"] for e in resp.json()["errors"]}
    assert fields == {"date", "recipe_id"}


# ---------- READ ----------

def test_get_meal_plan_by_id(client, make_recipe):
    recipe = make_recipe("Omelette")
    created = client.post(BASE, json=plan_body(recipe, meal_type="breakfast")).json()
    resp = client.get(f"{BASE}/{created['id']}")
    assert resp.status_code == 200
    assert resp.json()["meal_type"] == "breakfast"


def test_get_missing_meal_plan_returns_404_with_message(client):
    resp = client.get(f"{BASE}/999")
    assert resp.status_code == 404
    assert resp.json() == {"detail": "Meal plan with id 999 not found"}


def test_list_meal_plans_filters_by_date_range_and_meal_type(client, make_recipe):
    recipe = make_recipe()
    client.post(BASE, json=plan_body(recipe, "2026-12-03", "dinner"))
    client.post(BASE, json=plan_body(recipe, "2026-12-01", "breakfast"))
    client.post(BASE, json=plan_body(recipe, "2026-12-02", "dinner"))

    everything = client.get(BASE).json()
    assert everything["total"] == 3
    # Oldest date first, regardless of creation order.
    assert [p["date"] for p in everything["items"]] == ["2026-12-01", "2026-12-02", "2026-12-03"]

    in_range = client.get(BASE, params={"date_from": "2026-12-02", "date_to": "2026-12-03"}).json()
    assert in_range["total"] == 2
    assert client.get(BASE, params={"meal_type": "dinner"}).json()["total"] == 2


def test_list_meal_plans_paginates(client, make_recipe):
    recipe = make_recipe()
    for day in ("2026-12-01", "2026-12-02", "2026-12-03"):
        client.post(BASE, json=plan_body(recipe, day))
    body = client.get(BASE, params={"limit": 1, "offset": 2}).json()
    assert body["total"] == 3
    assert [p["date"] for p in body["items"]] == ["2026-12-03"]


# ---------- UPDATE ----------

def test_update_meal_plan_replaces_fields(client, make_recipe):
    soup = make_recipe("Soup")
    stew = make_recipe("Stew", servings=5)
    created = client.post(BASE, json=plan_body(soup)).json()
    resp = client.put(f"{BASE}/{created['id']}", json=plan_body(stew, "2026-12-09", "lunch"))
    assert resp.status_code == 200
    data = resp.json()
    assert (data["recipe_title"], data["date"], data["meal_type"], data["servings"]) == (
        "Stew",
        "2026-12-09",
        "lunch",
        5,
    )
    # Change persisted, not just echoed back.
    assert client.get(f"{BASE}/{created['id']}").json()["recipe_title"] == "Stew"


def test_update_missing_meal_plan_returns_404(client, make_recipe):
    recipe = make_recipe()
    assert client.put(f"{BASE}/999", json=plan_body(recipe)).status_code == 404


def test_update_meal_plan_with_unknown_recipe_returns_400(client, make_recipe):
    recipe = make_recipe()
    created = client.post(BASE, json=plan_body(recipe)).json()
    bad = {"date": "2026-12-01", "meal_type": "dinner", "recipe_id": 55}
    assert client.put(f"{BASE}/{created['id']}", json=bad).status_code == 400


# ---------- DELETE ----------

def test_delete_meal_plan_returns_204_and_removes_it(client, make_recipe):
    recipe = make_recipe()
    created = client.post(BASE, json=plan_body(recipe)).json()
    resp = client.delete(f"{BASE}/{created['id']}")
    assert resp.status_code == 204
    assert resp.content == b""
    assert client.get(f"{BASE}/{created['id']}").status_code == 404
    # The recipe is no longer scheduled, so it can be deleted.
    assert client.delete(f"/api/v1/recipes/{recipe['id']}").status_code == 204


def test_delete_missing_meal_plan_returns_404(client):
    assert client.delete(f"{BASE}/999").status_code == 404


# ---------- SHOPPING LIST ----------

def test_shopping_list_scales_and_adds_up_ingredients(client, make_ingredient, make_recipe):
    pasta = make_ingredient("Spaghetti", "grains")
    garlic = make_ingredient("Garlic", "produce")
    # Recipe A feeds 2: 200 g spaghetti + 2 garlic. Recipe B feeds 4: 400 g spaghetti.
    a = make_recipe(
        "Aglio e Olio",
        servings=2,
        ingredients=[
            {"ingredient_id": pasta["id"], "quantity": 200, "unit": "g"},
            {"ingredient_id": garlic["id"], "quantity": 2, "unit": "pcs"},
        ],
    )
    b = make_recipe(
        "Bolognese",
        servings=4,
        ingredients=[{"ingredient_id": pasta["id"], "quantity": 400, "unit": "g"}],
    )
    client.post(BASE, json=plan_body(a, "2026-12-01", servings=4))  # x2  -> 400 g, 4 garlic
    client.post(BASE, json=plan_body(b, "2026-12-02", servings=2))  # x0.5 -> 200 g
    client.post(BASE, json=plan_body(a, "2026-12-20"))  # outside the range below

    resp = client.get(f"{BASE}/shopping-list", params={"date_from": "2026-12-01", "date_to": "2026-12-07"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["date_from"] == "2026-12-01" and body["date_to"] == "2026-12-07"
    # Sorted by category, then name: grains before produce.
    assert body["items"] == [
        {"ingredient_id": pasta["id"], "name": "Spaghetti", "category": "grains", "quantity": 600.0, "unit": "g"},
        {"ingredient_id": garlic["id"], "name": "Garlic", "category": "produce", "quantity": 4.0, "unit": "pcs"},
    ]


def test_shopping_list_for_empty_range_is_empty(client):
    resp = client.get(f"{BASE}/shopping-list", params={"date_from": "2026-12-01", "date_to": "2026-12-07"})
    assert resp.status_code == 200
    assert resp.json()["items"] == []


def test_shopping_list_requires_both_dates(client):
    resp = client.get(f"{BASE}/shopping-list", params={"date_from": "2026-12-01"})
    assert resp.status_code == 400
    assert resp.json()["errors"] == [
        {"location": "query", "field": "date_to", "message": "Field required"}
    ]


def test_shopping_list_rejects_reversed_range(client):
    resp = client.get(f"{BASE}/shopping-list", params={"date_from": "2026-12-09", "date_to": "2026-12-01"})
    assert resp.status_code == 400
    assert resp.json() == {"detail": "date_from must not be after date_to"}
