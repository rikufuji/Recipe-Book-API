"""Application entry point: creates the FastAPI app and wires everything up.

Run locally with:  uvicorn app.main:app --reload
Interactive docs:  http://127.0.0.1:8000/docs
"""

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.openapi.utils import get_openapi
from sqlalchemy import text
from sqlalchemy.orm import Session

from . import models  # noqa: F401  (import registers the tables on Base)
from .database import Base, engine, get_db
from .errors import register_error_handlers
from .routers import ingredients, meal_plans, recipes

VERSION = "1.0.2"


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Create database tables on startup if they do not exist yet."""
    Base.metadata.create_all(bind=engine)
    yield


DESCRIPTION = """
A RESTful API for keeping a personal recipe book: build an **ingredient**
catalogue, write **recipes** that use those ingredients, and schedule recipes
in **meal plans**. A shopping list can be generated for any date range.

All endpoints live under **/api/v1** and exchange JSON.

### Typical flow
1. `POST /ingredients` for each ingredient you use.
2. `POST /recipes` with `ingredients: [{ingredient_id, quantity, unit}]`.
3. `POST /meal-plans` to schedule a recipe on a date.
4. `GET /meal-plans/shopping-list?date_from=...&date_to=...` to shop.

### Errors
Every error body has a `detail` message; validation errors add an `errors` list.
* **400** - invalid input: `{"detail": "Validation failed", "errors": [{"location": "body", "field": "title", "message": "Field required"}]}`
* **404** - `{"detail": "Recipe with id 99 not found"}`
* **409** - conflict with existing data: `{"detail": "Ingredient 3 is used by 2 recipe(s) and cannot be deleted"}`
"""

TAGS = [
    {
        "name": "Recipes",
        "description": "The primary resource: recipes and their ingredient lines.",
    },
    {
        "name": "Ingredients",
        "description": "Reusable ingredient catalogue used by recipes.",
    },
    {
        "name": "Meal plans",
        "description": "Recipes scheduled on dates, plus the shopping list.",
    },
]

app = FastAPI(
    title="Recipe Book API",
    version=VERSION,
    description=DESCRIPTION,
    openapi_tags=TAGS,
    lifespan=lifespan,
)

register_error_handlers(app)
app.include_router(recipes.router)
app.include_router(ingredients.router)
app.include_router(meal_plans.router)


def custom_openapi() -> dict:
    """Build the OpenAPI document, replacing FastAPI's default 422 with our 400.

    FastAPI documents validation failures as "422 HTTPValidationError". This API
    answers 400 with its own error shape (see errors.py), so the automatic 422
    entries and their schemas are removed to keep the contract truthful.
    """
    if app.openapi_schema:
        return app.openapi_schema
    schema = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        tags=TAGS,
        routes=app.routes,
    )
    for path_item in schema["paths"].values():
        for operation in path_item.values():
            operation["responses"].pop("422", None)
    for unused in ("HTTPValidationError", "ValidationError"):
        schema.get("components", {}).get("schemas", {}).pop(unused, None)
    app.openapi_schema = schema
    return schema


app.openapi = custom_openapi


@app.get("/", include_in_schema=False)
def root():
    """Tiny landing response pointing developers to the docs."""
    return {"name": "Recipe Book API", "docs": "/docs", "version": VERSION}


@app.get("/health", include_in_schema=False)
def health(db: Session = Depends(get_db)):
    """Liveness/readiness probe used by Docker and the CD pipeline.

    Runs a trivial query so a 200 proves the app *and* its database work.
    """
    db.execute(text("SELECT 1"))
    return {"status": "ok", "version": VERSION}
