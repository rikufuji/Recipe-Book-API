"""Routes for the /api/v1/recipes resource (the primary resource).

Each route maps one HTTP method to one CRUD action. Actions are never put in
the URL (no /deleteRecipe); the method says what to do, the URL says to what.
"""
from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from .. import schemas
from ..crud import recipes as crud
from ..database import get_db
from ..responses import BAD_REQUEST, conflict, not_found

router = APIRouter(prefix="/api/v1/recipes", tags=["Recipes"])


@router.post(
    "",
    response_model=schemas.RecipeRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a recipe",
    responses={400: BAD_REQUEST},
)
def create_recipe(payload: schemas.RecipeCreate, db: Session = Depends(get_db)):
    """Add a recipe with its ingredient lines. Only `title` is required.

    Every `ingredient_id` must already exist (create ingredients first).
    """
    return crud.create_recipe(db, payload)


@router.get(
    "",
    response_model=schemas.RecipeList,
    summary="List recipes",
    responses={400: BAD_REQUEST},
)
def list_recipes(
    difficulty: schemas.Difficulty | None = Query(None, description="Filter by difficulty"),
    search: str | None = Query(None, description="Substring match on title"),
    ingredient_id: int | None = Query(None, ge=1, description="Only recipes that use this ingredient"),
    max_minutes: int | None = Query(
        None, ge=0, description="Only recipes whose prep + cook time is at most this many minutes"
    ),
    limit: int = Query(20, ge=1, le=100, description="Page size"),
    offset: int = Query(0, ge=0, description="Items to skip"),
    db: Session = Depends(get_db),
):
    """Return recipes, optionally filtered and paginated."""
    items, total = crud.list_recipes(
        db,
        difficulty=difficulty.value if difficulty else None,
        search=search,
        ingredient_id=ingredient_id,
        max_minutes=max_minutes,
        limit=limit,
        offset=offset,
    )
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@router.get(
    "/{recipe_id}",
    response_model=schemas.RecipeRead,
    summary="Get one recipe",
    responses={400: BAD_REQUEST, 404: not_found("Recipe")},
)
def get_recipe(recipe_id: int, db: Session = Depends(get_db)):
    """Return a single recipe, including its ingredient lines."""
    return crud.get_recipe_or_404(db, recipe_id)


@router.put(
    "/{recipe_id}",
    response_model=schemas.RecipeRead,
    summary="Update a recipe",
    responses={400: BAD_REQUEST, 404: not_found("Recipe")},
)
def update_recipe(recipe_id: int, payload: schemas.RecipeUpdate, db: Session = Depends(get_db)):
    """Replace a recipe and its ingredient list. Send the full object, as with any PUT."""
    recipe = crud.get_recipe_or_404(db, recipe_id)
    return crud.replace_recipe(db, recipe, payload)


@router.delete(
    "/{recipe_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a recipe",
    responses={
        400: BAD_REQUEST,
        404: not_found("Recipe"),
        409: conflict("Recipe 4 is used in 1 meal plan(s) and cannot be deleted"),
    },
)
def delete_recipe(recipe_id: int, db: Session = Depends(get_db)):
    """Delete a recipe and its ingredient lines. Fails with 409 while it is in a meal plan."""
    recipe = crud.get_recipe_or_404(db, recipe_id)
    crud.delete_recipe(db, recipe)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
