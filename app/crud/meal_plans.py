"""Create / Read / Update / Delete for meal plans, plus the shopping list."""
import datetime as dt

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import models, schemas
from ..errors import BadRequestError, NotFoundError


def _recipe_or_400(db: Session, recipe_id: int) -> models.Recipe:
    """Look up the recipe named in a request body (a bad id is a client error)."""
    recipe = db.get(models.Recipe, recipe_id)
    if recipe is None:
        raise BadRequestError(f"Recipe with id {recipe_id} does not exist")
    return recipe


def create_meal_plan(db: Session, data: schemas.MealPlanCreate) -> models.MealPlan:
    """Schedule a recipe; servings default to the recipe's own servings."""
    recipe = _recipe_or_400(db, data.recipe_id)
    values = data.model_dump()
    values["servings"] = data.servings or recipe.servings
    plan = models.MealPlan(**values)
    db.add(plan)
    db.commit()
    db.refresh(plan)
    return plan


def get_meal_plan_or_404(db: Session, plan_id: int) -> models.MealPlan:
    """Return one meal plan entry, or raise the 404 error."""
    plan = db.get(models.MealPlan, plan_id)
    if plan is None:
        raise NotFoundError("Meal plan", plan_id)
    return plan


def list_meal_plans(
    db: Session,
    date_from: dt.date | None = None,
    date_to: dt.date | None = None,
    meal_type: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> tuple[list[models.MealPlan], int]:
    """Return a page of meal plan entries (oldest date first) plus the total."""
    conditions = []
    if date_from:
        conditions.append(models.MealPlan.date >= date_from)
    if date_to:
        conditions.append(models.MealPlan.date <= date_to)
    if meal_type:
        conditions.append(models.MealPlan.meal_type == meal_type)

    total = db.scalar(select(func.count()).select_from(models.MealPlan).where(*conditions)) or 0
    query = select(models.MealPlan).where(*conditions)
    items = db.scalars(
        query.order_by(models.MealPlan.date, models.MealPlan.id).limit(limit).offset(offset)
    ).all()
    return list(items), total


def replace_meal_plan(
    db: Session, plan: models.MealPlan, data: schemas.MealPlanUpdate
) -> models.MealPlan:
    """Overwrite every editable field of a meal plan entry (PUT semantics)."""
    recipe = _recipe_or_400(db, data.recipe_id)
    values = data.model_dump()
    values["servings"] = data.servings or recipe.servings
    for field, value in values.items():
        setattr(plan, field, value)
    db.commit()
    db.refresh(plan)
    return plan


def delete_meal_plan(db: Session, plan: models.MealPlan) -> None:
    """Remove a meal plan entry."""
    db.delete(plan)
    db.commit()


def build_shopping_list(db: Session, date_from: dt.date, date_to: dt.date) -> dict:
    """Add up the ingredients for every meal planned between two dates (inclusive).

    Each recipe line is scaled by (servings planned / servings the recipe is
    written for), then summed per ingredient and unit.
    """
    plans = db.scalars(
        select(models.MealPlan).where(models.MealPlan.date.between(date_from, date_to))
    ).all()

    totals: dict[tuple[int, str], dict] = {}
    for plan in plans:
        scale = plan.servings / plan.recipe.servings
        for line in plan.recipe.ingredients:
            key = (line.ingredient_id, line.unit)
            entry = totals.setdefault(
                key,
                {
                    "ingredient_id": line.ingredient_id,
                    "name": line.ingredient.name,
                    "category": line.ingredient.category,
                    "quantity": 0.0,
                    "unit": line.unit,
                },
            )
            entry["quantity"] += line.quantity * scale

    items = sorted(totals.values(), key=lambda item: (item["category"], item["name"].lower()))
    for item in items:
        item["quantity"] = round(item["quantity"], 2)
    return {"date_from": date_from, "date_to": date_to, "items": items}
