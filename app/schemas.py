"""Pydantic schemas: define and validate request/response JSON shapes.

These also drive the generated OpenAPI documentation, so the examples and
descriptions here show up in Swagger UI.
"""
import datetime as dt
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator


# ---------------------------------------------------------------- enums ----
class Difficulty(str, Enum):
    """How hard a recipe is to cook."""

    easy = "easy"
    medium = "medium"
    hard = "hard"


class MealType(str, Enum):
    """Which meal of the day a recipe is planned for."""

    breakfast = "breakfast"
    lunch = "lunch"
    dinner = "dinner"
    snack = "snack"


class IngredientCategory(str, Enum):
    """Grocery-aisle style grouping used to sort shopping lists."""

    produce = "produce"
    dairy = "dairy"
    meat_seafood = "meat_seafood"
    grains = "grains"
    pantry = "pantry"
    spices = "spices"
    other = "other"


# `use_enum_values` stores plain strings, which is what the database holds.
# `str_strip_whitespace` trims accidental spaces around text fields.
_INPUT_CONFIG = ConfigDict(use_enum_values=True, str_strip_whitespace=True)


# --------------------------------------------------------------- errors ----
class FieldError(BaseModel):
    """One invalid field inside a 400 response."""

    location: str = Field(..., description="Where the bad value was: body, query or path.", examples=["body"])
    field: str = Field(..., description="Name of the invalid field.", examples=["title"])
    message: str = Field(..., description="What is wrong with it.", examples=["Field required"])


class ErrorResponse(BaseModel):
    """Standard error body used by every 400, 404 and 409 response."""

    detail: str = Field(..., examples=["Recipe with id 99 not found"])
    errors: list[FieldError] | None = Field(
        None, description="Only present on 400 validation errors: one entry per invalid field."
    )


# ---------------------------------------------------------- ingredients ----
class IngredientBase(BaseModel):
    """Fields shared by create and update payloads."""

    model_config = _INPUT_CONFIG

    name: str = Field(..., min_length=1, max_length=100, examples=["Spaghetti"])
    category: IngredientCategory = Field(IngredientCategory.other, examples=["grains"])


class IngredientCreate(IngredientBase):
    """Body for POST /api/v1/ingredients."""


class IngredientUpdate(IngredientBase):
    """Body for PUT /api/v1/ingredients/{id} (full replace)."""


class IngredientRead(IngredientBase):
    """Ingredient as returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., examples=[1])


class IngredientList(BaseModel):
    """Paginated list of ingredients."""

    items: list[IngredientRead]
    total: int = Field(..., description="Total ingredients matching the filters.", examples=[12])
    limit: int = Field(..., examples=[20])
    offset: int = Field(..., examples=[0])


# -------------------------------------------------------------- recipes ----
class RecipeIngredientIn(BaseModel):
    """One ingredient line inside a recipe request."""

    model_config = _INPUT_CONFIG

    ingredient_id: int = Field(..., ge=1, description="Id of an existing ingredient.", examples=[1])
    quantity: float = Field(..., gt=0, examples=[200])
    unit: str = Field(..., min_length=1, max_length=20, examples=["g"])


class RecipeIngredientOut(BaseModel):
    """One ingredient line inside a recipe response (includes the name)."""

    model_config = ConfigDict(from_attributes=True)

    ingredient_id: int = Field(..., examples=[1])
    name: str = Field(..., examples=["Spaghetti"])
    quantity: float = Field(..., examples=[200])
    unit: str = Field(..., examples=["g"])


class RecipeBase(BaseModel):
    """Fields shared by create and update payloads."""

    model_config = _INPUT_CONFIG

    title: str = Field(..., min_length=1, max_length=200, examples=["Spaghetti Aglio e Olio"])
    description: str | None = Field(None, max_length=1000, examples=["Fast pantry pasta."])
    instructions: str | None = Field(
        None, max_length=5000, examples=["Boil pasta. Fry garlic in oil. Toss together."]
    )
    prep_minutes: int | None = Field(None, ge=0, le=10000, examples=[10])
    cook_minutes: int | None = Field(None, ge=0, le=10000, examples=[15])
    servings: int = Field(2, ge=1, le=100, description="How many people the recipe feeds.", examples=[2])
    difficulty: Difficulty = Field(Difficulty.easy, examples=["easy"])
    ingredients: list[RecipeIngredientIn] = Field(
        default_factory=list, max_length=100, description="Ingredient lines; each ingredient at most once."
    )

    @field_validator("ingredients")
    @classmethod
    def no_duplicate_ingredients(cls, lines: list[RecipeIngredientIn]):
        """The same ingredient may appear only once per recipe."""
        ids = [line.ingredient_id for line in lines]
        if len(ids) != len(set(ids)):
            raise ValueError("the same ingredient_id appears more than once")
        return lines


class RecipeCreate(RecipeBase):
    """Body for POST /api/v1/recipes."""


class RecipeUpdate(RecipeBase):
    """Body for PUT /api/v1/recipes/{id} (full replace, including ingredients)."""


class RecipeRead(BaseModel):
    """Recipe as returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., examples=[1])
    title: str
    description: str | None
    instructions: str | None
    prep_minutes: int | None
    cook_minutes: int | None
    servings: int
    difficulty: Difficulty
    ingredients: list[RecipeIngredientOut]
    created_at: dt.datetime
    updated_at: dt.datetime


class RecipeList(BaseModel):
    """Paginated list of recipes."""

    items: list[RecipeRead]
    total: int = Field(..., description="Total recipes matching the filters.", examples=[8])
    limit: int = Field(..., examples=[20])
    offset: int = Field(..., examples=[0])


# ----------------------------------------------------------- meal plans ----
class MealPlanBase(BaseModel):
    """Fields shared by create and update payloads."""

    model_config = _INPUT_CONFIG

    date: dt.date = Field(..., description="Day of the meal (YYYY-MM-DD).", examples=["2026-12-01"])
    meal_type: MealType = Field(..., examples=["dinner"])
    recipe_id: int = Field(..., ge=1, description="Id of an existing recipe.", examples=[1])
    servings: int | None = Field(
        None,
        ge=1,
        le=100,
        description="People to cook for. Defaults to the recipe's own servings.",
        examples=[4],
    )
    notes: str | None = Field(None, max_length=500, examples=["Friends coming over."])


class MealPlanCreate(MealPlanBase):
    """Body for POST /api/v1/meal-plans."""


class MealPlanUpdate(MealPlanBase):
    """Body for PUT /api/v1/meal-plans/{id} (full replace)."""


class MealPlanRead(BaseModel):
    """Meal plan entry as returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., examples=[1])
    date: dt.date
    meal_type: MealType
    recipe_id: int
    recipe_title: str = Field(..., examples=["Spaghetti Aglio e Olio"])
    servings: int = Field(..., description="Always filled in (recipe default if not sent).")
    notes: str | None
    created_at: dt.datetime
    updated_at: dt.datetime


class MealPlanList(BaseModel):
    """Paginated list of meal plan entries."""

    items: list[MealPlanRead]
    total: int = Field(..., description="Total entries matching the filters.", examples=[5])
    limit: int = Field(..., examples=[20])
    offset: int = Field(..., examples=[0])


class ShoppingListItem(BaseModel):
    """One line of a shopping list: total amount of one ingredient in one unit."""

    ingredient_id: int = Field(..., examples=[1])
    name: str = Field(..., examples=["Spaghetti"])
    category: IngredientCategory
    quantity: float = Field(..., examples=[600])
    unit: str = Field(..., examples=["g"])


class ShoppingList(BaseModel):
    """Ingredients needed for every meal planned in a date range."""

    date_from: dt.date
    date_to: dt.date
    items: list[ShoppingListItem]
