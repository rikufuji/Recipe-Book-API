"""Create / Read / Update / Delete for ingredients."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import models, schemas
from ..errors import ConflictError, NotFoundError
from .common import contains


def _ensure_name_free(db: Session, name: str, exclude_id: int | None = None) -> None:
    """Raise 409 if another ingredient already uses this name (case-insensitive)."""
    query = select(models.Ingredient.id).where(func.lower(models.Ingredient.name) == name.lower())
    if exclude_id is not None:
        query = query.where(models.Ingredient.id != exclude_id)
    if db.scalar(query) is not None:
        raise ConflictError(f"An ingredient named '{name}' already exists")


def create_ingredient(db: Session, data: schemas.IngredientCreate) -> models.Ingredient:
    """Insert a new ingredient and return it."""
    _ensure_name_free(db, data.name)
    ingredient = models.Ingredient(**data.model_dump())
    db.add(ingredient)
    db.commit()
    db.refresh(ingredient)
    return ingredient


def get_ingredient_or_404(db: Session, ingredient_id: int) -> models.Ingredient:
    """Return one ingredient, or raise the 404 error."""
    ingredient = db.get(models.Ingredient, ingredient_id)
    if ingredient is None:
        raise NotFoundError("Ingredient", ingredient_id)
    return ingredient


def list_ingredients(
    db: Session,
    category: str | None = None,
    search: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> tuple[list[models.Ingredient], int]:
    """Return a page of ingredients plus the total count, with optional filters."""
    conditions = []
    if category:
        conditions.append(models.Ingredient.category == category)
    if search:
        conditions.append(contains(models.Ingredient.name, search))

    total = db.scalar(select(func.count()).select_from(models.Ingredient).where(*conditions)) or 0
    query = select(models.Ingredient).where(*conditions)
    items = db.scalars(query.order_by(models.Ingredient.name).limit(limit).offset(offset)).all()
    return list(items), total


def replace_ingredient(
    db: Session, ingredient: models.Ingredient, data: schemas.IngredientUpdate
) -> models.Ingredient:
    """Overwrite every editable field of an ingredient (PUT semantics)."""
    _ensure_name_free(db, data.name, exclude_id=ingredient.id)
    for field, value in data.model_dump().items():
        setattr(ingredient, field, value)
    db.commit()
    db.refresh(ingredient)
    return ingredient


def delete_ingredient(db: Session, ingredient: models.Ingredient) -> None:
    """Delete an ingredient, unless a recipe still uses it (then 409)."""
    used_by = db.scalar(
        select(func.count(func.distinct(models.RecipeIngredient.recipe_id))).where(
            models.RecipeIngredient.ingredient_id == ingredient.id
        )
    )
    if used_by:
        raise ConflictError(
            f"Ingredient {ingredient.id} is used by {used_by} recipe(s) and cannot be deleted"
        )
    db.delete(ingredient)
    db.commit()
