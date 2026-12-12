# Recipe Book API: User Guide

## 1. Project Overview

**The problem.** Home cooks keep recipes in bookmarks, screenshots and group chats, and every week they redo the same chores: decide what to cook, work out what to buy, and add up quantities by hand. The Recipe Book API gives one programmable home for all of it. Any client (a web app, a phone app, a script) can store ingredients and recipes, plan which recipe is cooked on which day, and ask the API for a combined shopping list.

**Primary resource:** `recipe`. Two supporting resources, `ingredient` and `meal plan`, each have full CRUD too.

### How the resources relate

```
Ingredient ──< recipe line (quantity + unit) >── Recipe ──< Meal plan entry (date + meal)
```

An ingredient is stored once ("Garlic") and reused by many recipes. A recipe line says how much of it one recipe needs. A meal plan entry schedules one recipe on one date.

### Recipe

| Field          | Type                | Required | Notes                                                    |
|----------------|---------------------|----------|----------------------------------------------------------|
| `id`           | integer             | auto     | Assigned by the server                                   |
| `title`        | string (1-200)      | yes      |                                                          |
| `description`  | string (max 1000)   | no       |                                                          |
| `instructions` | string (max 5000)   | no       |                                                          |
| `prep_minutes` | integer (0-10000)   | no       |                                                          |
| `cook_minutes` | integer (0-10000)   | no       |                                                          |
| `servings`     | integer (1-100)     | no       | Default `2`. How many people the recipe feeds            |
| `difficulty`   | enum                | no       | `easy` (default), `medium`, `hard`                       |
| `ingredients`  | list of lines       | no       | `[{ingredient_id, quantity, unit}]`; each ingredient once |
| `created_at`   | datetime (UTC)      | auto     |                                                          |
| `updated_at`   | datetime (UTC)      | auto     |                                                          |

In responses each ingredient line also carries the ingredient's `name`.

### Ingredient

| Field      | Type           | Required | Notes                                                                    |
|------------|----------------|----------|--------------------------------------------------------------------------|
| `id`       | integer        | auto     |                                                                          |
| `name`     | string (1-100) | yes      | Unique, case-insensitive                                                 |
| `category` | enum           | no       | `produce`, `dairy`, `meat_seafood`, `grains`, `pantry`, `spices`, `other` (default) |

### Meal plan entry

| Field          | Type              | Required | Notes                                                          |
|----------------|-------------------|----------|----------------------------------------------------------------|
| `id`           | integer           | auto     |                                                                |
| `date`         | date (YYYY-MM-DD) | yes      |                                                                |
| `meal_type`    | enum              | yes      | `breakfast`, `lunch`, `dinner`, `snack`                        |
| `recipe_id`    | integer           | yes      | Must be an existing recipe                                     |
| `servings`     | integer (1-100)   | no       | People to cook for. Defaults to the recipe's own `servings`    |
| `notes`        | string (max 500)  | no       |                                                                |
| `recipe_title` | string            | auto     | Read-only, included in responses                               |

### Endpoints

| Action        | Method   | URL                                | Success |
|---------------|----------|------------------------------------|---------|
| Create recipe | `POST`   | `/api/v1/recipes`                  | 201     |
| List recipes  | `GET`    | `/api/v1/recipes`                  | 200     |
| Get recipe    | `GET`    | `/api/v1/recipes/{id}`             | 200     |
| Update recipe | `PUT`    | `/api/v1/recipes/{id}`             | 200     |
| Delete recipe | `DELETE` | `/api/v1/recipes/{id}`             | 204     |
| Create ingredient | `POST`   | `/api/v1/ingredients`          | 201     |
| List ingredients  | `GET`    | `/api/v1/ingredients`          | 200     |
| Get ingredient    | `GET`    | `/api/v1/ingredients/{id}`     | 200     |
| Update ingredient | `PUT`    | `/api/v1/ingredients/{id}`     | 200     |
| Delete ingredient | `DELETE` | `/api/v1/ingredients/{id}`     | 204     |
| Create meal plan  | `POST`   | `/api/v1/meal-plans`           | 201     |
| List meal plans   | `GET`    | `/api/v1/meal-plans`           | 200     |
| Shopping list     | `GET`    | `/api/v1/meal-plans/shopping-list?date_from=&date_to=` | 200 |
| Get meal plan     | `GET`    | `/api/v1/meal-plans/{id}`      | 200     |
| Update meal plan  | `PUT`    | `/api/v1/meal-plans/{id}`      | 200     |
| Delete meal plan  | `DELETE` | `/api/v1/meal-plans/{id}`      | 204     |

The full machine-readable contract is in `docs/openapi.json` and is served live at `/docs` (Swagger UI) and `/openapi.json`.

## 2. Architecture

```
┌──────────┐   HTTP + JSON    ┌─────────────────────────────┐    SQL     ┌──────────────┐
│  Client  │ ───────────────► │         API Server          │ ─────────► │   Database   │
│ (browser,│                  │  FastAPI (uvicorn)          │            │  SQLite file │
│  curl,   │ ◄─────────────── │  routers → crud → models    │ ◄───────── │ (recipes.db) │
│  Postman)│   JSON response  │  pydantic validates I/O     │   rows     │              │
└──────────┘                  └─────────────────────────────┘            └──────────────┘
```

Inside the API server, a request flows through four layers:

| Layer   | Files                    | Responsibility                                                    |
|---------|--------------------------|-------------------------------------------------------------------|
| Routes  | `app/routers/*.py`       | Map HTTP method + URL to an action; return status codes           |
| Schemas | `app/schemas.py`         | Validate request JSON, shape response JSON, feed the docs         |
| CRUD    | `app/crud/*.py`          | All database reads and writes, plus business rules                |
| Models  | `app/models.py`          | The `ingredients`, `recipes`, `recipe_ingredients`, `meal_plans` tables |

Errors are produced in one place (`app/errors.py`), so every failure has the same JSON shape.

```
recipe-book-api/
├── app/
│   ├── main.py          # creates the app, registers routers and error handlers
│   ├── database.py      # engine + session
│   ├── models.py        # tables
│   ├── schemas.py       # request/response shapes
│   ├── errors.py        # error classes + JSON error format
│   ├── responses.py     # error examples shown in the OpenAPI docs
│   ├── crud/            # database logic (ingredients, recipes, meal_plans)
│   └── routers/         # URL → function mapping (one file per resource)
├── tests/               # pytest suite (in-memory database)
├── docs/openapi.json    # generated API contract
├── scripts/export_openapi.py
├── README.md
└── USER_GUIDE.md
```

To add a new resource, add a model, schemas, a CRUD module and a router file, then include the router in `main.py`.

## 3. Setup Instructions

Requires Python 3.10 or newer.

```bash
git clone <your-repo-url> recipe-book-api
cd recipe-book-api
python -m venv .venv
.venv\Scripts\activate             # Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload      # creates recipes.db on first start
```

The API is now at `http://127.0.0.1:8000`. Open `/docs` for the interactive Swagger UI, where every endpoint can be tried from the browser.

- Run the tests with `pytest -v`. They use an in-memory database and never touch `recipes.db`.
- Set `DATABASE_URL` to use a different database (default `sqlite:///./recipes.db`).
- After changing a route or schema, regenerate the contract with `python scripts/export_openapi.py`. A test fails if `docs/openapi.json` is out of date.

## 4. Try It: a Five-Minute Tour

Create ingredients first, then a recipe that uses them, then schedule it:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/ingredients -H "Content-Type: application/json" \
     -d '{"name": "Spaghetti", "category": "grains"}'
curl -X POST http://127.0.0.1:8000/api/v1/ingredients -H "Content-Type: application/json" \
     -d '{"name": "Garlic", "category": "produce"}'

curl -X POST http://127.0.0.1:8000/api/v1/recipes -H "Content-Type: application/json" -d '{
  "title": "Spaghetti Aglio e Olio", "prep_minutes": 10, "cook_minutes": 15, "servings": 2,
  "ingredients": [{"ingredient_id": 1, "quantity": 200, "unit": "g"},
                  {"ingredient_id": 2, "quantity": 3, "unit": "cloves"}]}'

curl -X POST http://127.0.0.1:8000/api/v1/meal-plans -H "Content-Type: application/json" \
     -d '{"date": "2026-12-01", "meal_type": "dinner", "recipe_id": 1, "servings": 4}'

curl "http://127.0.0.1:8000/api/v1/meal-plans/shopping-list?date_from=2026-12-01&date_to=2026-12-07"
```

The last call returns the recipe scaled from 2 to 4 servings:

```json
{
  "date_from": "2026-12-01",
  "date_to": "2026-12-07",
  "items": [
    {"ingredient_id": 1, "name": "Spaghetti", "category": "grains", "quantity": 400.0, "unit": "g"},
    {"ingredient_id": 2, "name": "Garlic", "category": "produce", "quantity": 6.0, "unit": "cloves"}
  ]
}
```

A recipe response looks like this:

```json
{
  "id": 1,
  "title": "Spaghetti Aglio e Olio",
  "description": null,
  "instructions": null,
  "prep_minutes": 10,
  "cook_minutes": 15,
  "servings": 2,
  "difficulty": "easy",
  "ingredients": [
    {"ingredient_id": 1, "name": "Spaghetti", "quantity": 200.0, "unit": "g"},
    {"ingredient_id": 2, "name": "Garlic", "quantity": 3.0, "unit": "cloves"}
  ],
  "created_at": "2026-11-26T11:06:07.709964Z",
  "updated_at": "2026-11-26T11:06:07.709972Z"
}
```

## 5. Error Handling

Every error body has a `detail` message. Validation errors also list each bad field.

| Status | When                                                                                         | Body                                                                                      |
|--------|----------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------|
| 400    | Missing or invalid field, bad query parameter, malformed JSON, or non-numeric id            | `{"detail": "Validation failed", "errors": [{"location": "body", "field": "title", "message": "Field required"}]}` |
| 400    | Unknown id inside a request body                                                             | `{"detail": "Ingredient id(s) not found: 42"}` or `{"detail": "Recipe with id 77 does not exist"}` |
| 404    | No resource with that id (GET, PUT, DELETE), or unknown URL                                  | `{"detail": "Recipe with id 99 not found"}`                                               |
| 405    | Method not allowed on that URL (for example `DELETE /api/v1/recipes`)                        | `{"detail": "Method Not Allowed"}`                                                        |
| 409    | Duplicate ingredient name, or deleting something that is still in use                        | `{"detail": "Ingredient 3 is used by 2 recipe(s) and cannot be deleted"}`                 |

`errors[].location` is `body`, `query` or `path`; `errors[].field` names the field (nested fields look like `ingredients.0.quantity`).

## 6. API Design Choices

- **Plural nouns, no verbs in URLs** (`/recipes`, never `/getRecipe`). The HTTP method carries the action, so the same five operations work for every resource and the pattern is predictable.
- **`/api/v1` prefix.** Versioning in the path lets a future breaking change ship as `/api/v2` while existing clients keep working.
- **Correct status codes.** `201 Created` for POST, `204 No Content` for DELETE, `400` for bad input, `404` for a missing resource, `409` for a conflict. FastAPI's default `422` was replaced with `400` so the whole API uses the standard Bad Request code, with a readable per-field error list.
- **`PUT` means full replace.** It is idempotent: sending the same body twice leaves the same result. For a recipe, the ingredient list is replaced as a whole. A `PATCH` for partial updates would be a natural addition later.
- **Ingredients are their own resource.** Storing "Garlic" once and referencing it by id avoids typos like "garlic" vs "Garlic ", and makes the shopping list possible because the same ingredient can be added up across recipes.
- **Ingredient lines live inside the recipe body.** A recipe and its lines are always edited together, so one request creates or replaces both. Nothing is saved if any line is invalid.
- **`409 Conflict` protects data.** An ingredient used by a recipe, or a recipe scheduled in a meal plan, cannot be deleted. That keeps meal plans and shopping lists from silently losing data.
- **Filtering and pagination via query parameters** (`difficulty`, `search`, `ingredient_id`, `max_minutes`, `date_from`, `limit`, `offset`). A filtered list is still the same collection, so it belongs on `GET /recipes` instead of new URLs. `limit` is capped at 100.
- **Shopping list as a read-only sub-resource** (`GET /meal-plans/shopping-list`). It is a noun that is computed from the plans, not an action verb, and `GET` is correct because it changes nothing.
- **Business rules sit next to the data.** Field rules (like "each ingredient once per recipe") live in the schemas; reference checks and conflicts live in the CRUD layer, so they hold on every route.
- **Consistent error shape.** Every error is `{"detail": ...}`, produced by one module (`errors.py`).
- **UTC timestamps.** `created_at` and `updated_at` always end in `Z`, so clients never have to guess a timezone.
- **Layered code** (routes / schemas / CRUD / models) so each file has one job. Swapping SQLite for PostgreSQL only touches `database.py`.
- **FastAPI generates the OpenAPI spec** from the same schemas used for validation, so the docs cannot drift from the code. A test also checks that the committed `docs/openapi.json` matches the code.

## 7. Known Limitations

- No authentication; every client shares one recipe book.
- No `PATCH` (partial update).
- Shopping-list quantities are added per unit; "200 g" and "1 cup" of the same ingredient appear as two lines (no unit conversion).
- Tables are created at startup with `create_all`; a production system would use migrations (for example Alembic).
