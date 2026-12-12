"""ORM models (database tables).

Entity relationships:

    Ingredient 1 ---< RecipeIngredient >--- 1 Recipe 1 ---< MealPlan

* An ingredient is a reusable catalogue entry ("Garlic").
* RecipeIngredient links one ingredient to one recipe and stores how much of
  it the recipe needs ("2 pcs").
* A MealPlan row schedules one recipe for one date and meal.
"""
import datetime as dt

from sqlalchemy import Date, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import TypeDecorator

from .database import Base


class UTCDateTime(TypeDecorator):
    """DateTime that always comes back timezone-aware (UTC).

    SQLite has no real timezone support and returns naive datetimes. This
    wrapper stores UTC and re-attaches the tzinfo on the way out, so the JSON
    timestamps end in "Z" / "+00:00" and clients never have to guess.
    """

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is not None and value.tzinfo is not None:
            value = value.astimezone(dt.timezone.utc).replace(tzinfo=None)
        return value

    def process_result_value(self, value, dialect):
        return value.replace(tzinfo=dt.timezone.utc) if value is not None else None


def _utcnow() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


class Ingredient(Base):
    """A reusable ingredient, e.g. "Garlic" (stored once, used by many recipes)."""

    __tablename__ = "ingredients"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    category: Mapped[str] = mapped_column(String(30), nullable=False, default="other")

    # Every recipe line that uses this ingredient (needed to block deletion).
    recipe_links: Mapped[list["RecipeIngredient"]] = relationship(back_populates="ingredient")


class Recipe(Base):
    """A recipe (the primary resource of this API)."""

    __tablename__ = "recipes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    instructions: Mapped[str | None] = mapped_column(Text, nullable=True)
    prep_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cook_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    servings: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    difficulty: Mapped[str] = mapped_column(String(10), nullable=False, default="easy")
    created_at: Mapped[dt.datetime] = mapped_column(UTCDateTime, default=_utcnow)
    updated_at: Mapped[dt.datetime] = mapped_column(UTCDateTime, default=_utcnow, onupdate=_utcnow)

    # Deleting a recipe also deletes its ingredient lines (delete-orphan).
    ingredients: Mapped[list["RecipeIngredient"]] = relationship(
        back_populates="recipe",
        cascade="all, delete-orphan",
        order_by="RecipeIngredient.id",
        lazy="selectin",
    )


class RecipeIngredient(Base):
    """One line of a recipe: how much of one ingredient it needs."""

    __tablename__ = "recipe_ingredients"
    # The same ingredient may appear only once per recipe.
    __table_args__ = (UniqueConstraint("recipe_id", "ingredient_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    recipe_id: Mapped[int] = mapped_column(ForeignKey("recipes.id"), nullable=False)
    ingredient_id: Mapped[int] = mapped_column(ForeignKey("ingredients.id"), nullable=False)
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(20), nullable=False)

    recipe: Mapped["Recipe"] = relationship(back_populates="ingredients")
    ingredient: Mapped["Ingredient"] = relationship(back_populates="recipe_links", lazy="joined")

    @property
    def name(self) -> str:
        """Ingredient name, exposed so the response schema can include it."""
        return self.ingredient.name


class MealPlan(Base):
    """A recipe scheduled for a specific date and meal."""

    __tablename__ = "meal_plans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    date: Mapped[dt.date] = mapped_column(Date, nullable=False, index=True)
    meal_type: Mapped[str] = mapped_column(String(20), nullable=False)
    recipe_id: Mapped[int] = mapped_column(ForeignKey("recipes.id"), nullable=False)
    servings: Mapped[int] = mapped_column(Integer, nullable=False)
    notes: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[dt.datetime] = mapped_column(UTCDateTime, default=_utcnow)
    updated_at: Mapped[dt.datetime] = mapped_column(UTCDateTime, default=_utcnow, onupdate=_utcnow)

    recipe: Mapped["Recipe"] = relationship(lazy="joined")

    @property
    def recipe_title(self) -> str:
        """Title of the scheduled recipe, exposed for the response schema."""
        return self.recipe.title
