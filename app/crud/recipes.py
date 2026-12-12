"""Create / Read / Update / Delete for recipes (and their ingredient lines)."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import models, schemas
from ..errors import BadRequestError, ConflictError, NotFoundError
from .common import contains


def _build_lines(
    db: Session, lines: list[schemas.RecipeIngredientIn]
) -> list[models.RecipeIngredient]:
    """Turn request lines into ORM rows, checking every ingredient id exists."""
    wanted = {line.ingredient_id for line in lines}
    if wanted:
        found = set(
            db.scalars(select(models.Ingredient.id).where(models.Ingredient.id.in_(wanted)))
        )
        missing = sorted(wanted - found)
        if missing:
            raise BadRequestError(
                "Ingredient id(s) not found: " + ", ".join(str(i) for i in missing)
            )
    return [
        models.RecipeIngredient(
            ingredient_id=line.ingredient_id, quantity=line.quantity, unit=line.unit
        )
        for line in lines
    ]


def create_recipe(db: Session, data: schemas.RecipeCreate) -> models.Recipe:
    """Insert a recipe together with its ingredient lines."""
    lines = _build_lines(db, data.ingredients)  # validate before writing anything
    recipe = models.Recipe(**data.model_dump(exclude={"ingredients"}))
    recipe.ingredients = lines
    db.add(recipe)
    db.commit()
    db.refresh(recipe)
    return recipe


def get_recipe_or_404(db: Session, recipe_id: int) -> models.Recipe:
    """Return one recipe, or raise the 404 error."""
    recipe = db.get(models.Recipe, recipe_id)
    if recipe is None:
        raise NotFoundError("Recipe", recipe_id)
    return recipe


def list_recipes(
    db: Session,
    difficulty: str | None = None,
    search: str | None = None,
    ingredient_id: int | None = None,
    max_minutes: int | None = None,
    limit: int = 20,
    offset: int = 0,
) -> tuple[list[models.Recipe], int]:
    """Return a page of recipes plus the total count, with optional filters."""
    conditions = []
    if difficulty:
        conditions.append(models.Recipe.difficulty == difficulty)
    if search:
        conditions.append(contains(models.Recipe.title, search))
    if ingredient_id is not None:
        # Recipes that have a line for this ingredient.
        conditions.append(
            models.Recipe.id.in_(
                select(models.RecipeIngredient.recipe_id).where(
                    models.RecipeIngredient.ingredient_id == ingredient_id
                )
            )
        )
    if max_minutes is not None:
        # Missing prep/cook times count as 0.
        total_time = func.coalesce(models.Recipe.prep_minutes, 0) + func.coalesce(
            models.Recipe.cook_minutes, 0
        )
        conditions.append(total_time <= max_minutes)

    total = db.scalar(select(func.count()).select_from(models.Recipe).where(*conditions)) or 0
    query = select(models.Recipe).where(*conditions)
    items = db.scalars(query.order_by(models.Recipe.id).limit(limit).offset(offset)).all()
    return list(items), total


def replace_recipe(db: Session, recipe: models.Recipe, data: schemas.RecipeUpdate) -> models.Recipe:
    """Overwrite a recipe and its whole ingredient list (PUT semantics)."""
    lines = _build_lines(db, data.ingredients)  # validate before changing anything
    for field, value in data.model_dump(exclude={"ingredients"}).items():
        setattr(recipe, field, value)
    # Delete the old lines first (flush) so re-adding the same ingredient does
    # not trip the unique (recipe, ingredient) constraint.
    recipe.ingredients.clear()
    db.flush()
    recipe.ingredients.extend(lines)
    db.commit()
    db.refresh(recipe)
    return recipe


def delete_recipe(db: Session, recipe: models.Recipe) -> None:
    """Delete a recipe, unless it is scheduled in a meal plan (then 409)."""
    planned = db.scalar(
        select(func.count()).select_from(models.MealPlan).where(models.MealPlan.recipe_id == recipe.id)
    )
    if planned:
        raise ConflictError(
            f"Recipe {recipe.id} is used in {planned} meal plan(s) and cannot be deleted"
        )
    db.delete(recipe)
    db.commit()
