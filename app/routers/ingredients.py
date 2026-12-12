"""Routes for the /api/v1/ingredients resource.

Each route maps one HTTP method to one CRUD action. Actions are never put in
the URL (no /deleteIngredient); the method says what to do, the URL says to what.
"""
from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from .. import schemas
from ..crud import ingredients as crud
from ..database import get_db
from ..responses import BAD_REQUEST, conflict, not_found

router = APIRouter(prefix="/api/v1/ingredients", tags=["Ingredients"])


@router.post(
    "",
    response_model=schemas.IngredientRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create an ingredient",
    responses={
        400: BAD_REQUEST,
        409: conflict("An ingredient named 'Garlic' already exists"),
    },
)
def create_ingredient(payload: schemas.IngredientCreate, db: Session = Depends(get_db)):
    """Add an ingredient to the catalogue. Names are unique (case-insensitive)."""
    return crud.create_ingredient(db, payload)


@router.get(
    "",
    response_model=schemas.IngredientList,
    summary="List ingredients",
    responses={400: BAD_REQUEST},
)
def list_ingredients(
    category: schemas.IngredientCategory | None = Query(None, description="Filter by category"),
    search: str | None = Query(None, description="Substring match on name"),
    limit: int = Query(20, ge=1, le=100, description="Page size"),
    offset: int = Query(0, ge=0, description="Items to skip"),
    db: Session = Depends(get_db),
):
    """Return ingredients (A-Z by name), optionally filtered and paginated."""
    items, total = crud.list_ingredients(
        db,
        category=category.value if category else None,
        search=search,
        limit=limit,
        offset=offset,
    )
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@router.get(
    "/{ingredient_id}",
    response_model=schemas.IngredientRead,
    summary="Get one ingredient",
    responses={400: BAD_REQUEST, 404: not_found("Ingredient")},
)
def get_ingredient(ingredient_id: int, db: Session = Depends(get_db)):
    """Return a single ingredient by its id."""
    return crud.get_ingredient_or_404(db, ingredient_id)


@router.put(
    "/{ingredient_id}",
    response_model=schemas.IngredientRead,
    summary="Update an ingredient",
    responses={
        400: BAD_REQUEST,
        404: not_found("Ingredient"),
        409: conflict("An ingredient named 'Garlic' already exists"),
    },
)
def update_ingredient(
    ingredient_id: int, payload: schemas.IngredientUpdate, db: Session = Depends(get_db)
):
    """Replace an ingredient's fields. Send the full object, as with any PUT."""
    ingredient = crud.get_ingredient_or_404(db, ingredient_id)
    return crud.replace_ingredient(db, ingredient, payload)


@router.delete(
    "/{ingredient_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an ingredient",
    responses={
        400: BAD_REQUEST,
        404: not_found("Ingredient"),
        409: conflict("Ingredient 3 is used by 2 recipe(s) and cannot be deleted"),
    },
)
def delete_ingredient(ingredient_id: int, db: Session = Depends(get_db)):
    """Delete an ingredient. Fails with 409 while any recipe still uses it."""
    ingredient = crud.get_ingredient_or_404(db, ingredient_id)
    crud.delete_ingredient(db, ingredient)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
