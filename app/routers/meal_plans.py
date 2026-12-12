"""Routes for the /api/v1/meal-plans resource.

A meal plan entry schedules one recipe for one date and meal. The read-only
`/meal-plans/shopping-list` sub-resource adds up the ingredients for a date range.
"""
import datetime as dt

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from .. import schemas
from ..crud import meal_plans as crud
from ..database import get_db
from ..errors import BadRequestError
from ..responses import BAD_REQUEST, not_found

router = APIRouter(prefix="/api/v1/meal-plans", tags=["Meal plans"])


@router.post(
    "",
    response_model=schemas.MealPlanRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a meal plan entry",
    responses={400: BAD_REQUEST},
)
def create_meal_plan(payload: schemas.MealPlanCreate, db: Session = Depends(get_db)):
    """Schedule a recipe for a date and meal. `recipe_id` must already exist."""
    return crud.create_meal_plan(db, payload)


@router.get(
    "",
    response_model=schemas.MealPlanList,
    summary="List meal plan entries",
    responses={400: BAD_REQUEST},
)
def list_meal_plans(
    date_from: dt.date | None = Query(None, description="Earliest date, inclusive (YYYY-MM-DD)"),
    date_to: dt.date | None = Query(None, description="Latest date, inclusive (YYYY-MM-DD)"),
    meal_type: schemas.MealType | None = Query(None, description="Filter by meal"),
    limit: int = Query(20, ge=1, le=100, description="Page size"),
    offset: int = Query(0, ge=0, description="Items to skip"),
    db: Session = Depends(get_db),
):
    """Return planned meals (oldest date first), optionally filtered and paginated."""
    items, total = crud.list_meal_plans(
        db,
        date_from=date_from,
        date_to=date_to,
        meal_type=meal_type.value if meal_type else None,
        limit=limit,
        offset=offset,
    )
    return {"items": items, "total": total, "limit": limit, "offset": offset}


# Declared before "/{plan_id}" so the fixed path is matched first.
@router.get(
    "/shopping-list",
    response_model=schemas.ShoppingList,
    summary="Get a shopping list for a date range",
    responses={400: BAD_REQUEST},
)
def get_shopping_list(
    date_from: dt.date = Query(..., description="First day, inclusive (YYYY-MM-DD)"),
    date_to: dt.date = Query(..., description="Last day, inclusive (YYYY-MM-DD)"),
    db: Session = Depends(get_db),
):
    """Total up every ingredient needed for the meals planned in the date range.

    Amounts are scaled to the servings planned and grouped by ingredient and unit.
    """
    if date_from > date_to:
        raise BadRequestError("date_from must not be after date_to")
    return crud.build_shopping_list(db, date_from, date_to)


@router.get(
    "/{plan_id}",
    response_model=schemas.MealPlanRead,
    summary="Get one meal plan entry",
    responses={400: BAD_REQUEST, 404: not_found("Meal plan")},
)
def get_meal_plan(plan_id: int, db: Session = Depends(get_db)):
    """Return a single meal plan entry by its id."""
    return crud.get_meal_plan_or_404(db, plan_id)


@router.put(
    "/{plan_id}",
    response_model=schemas.MealPlanRead,
    summary="Update a meal plan entry",
    responses={400: BAD_REQUEST, 404: not_found("Meal plan")},
)
def update_meal_plan(plan_id: int, payload: schemas.MealPlanUpdate, db: Session = Depends(get_db)):
    """Replace a meal plan entry. Send the full object, as with any PUT."""
    plan = crud.get_meal_plan_or_404(db, plan_id)
    return crud.replace_meal_plan(db, plan, payload)


@router.delete(
    "/{plan_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a meal plan entry",
    responses={400: BAD_REQUEST, 404: not_found("Meal plan")},
)
def delete_meal_plan(plan_id: int, db: Session = Depends(get_db)):
    """Delete a meal plan entry. Returns an empty 204 response on success."""
    plan = crud.get_meal_plan_or_404(db, plan_id)
    crud.delete_meal_plan(db, plan)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
