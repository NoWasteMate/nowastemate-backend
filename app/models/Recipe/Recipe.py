from enum import Enum
from typing import Optional
from pydantic import BaseModel
from app.models.Recipe.Ingredient import Ingredient

class RecipeCategory(str, Enum):
    soup = "soup"
    salad = "salad"
    pasta = "pasta"
    handheld = "handheld"
    breakfast = "breakfast"
    dessert = "dessert"
    drink = "drink"
    platedMain = "platedMain"
    general = "general"

class Recipe(BaseModel):
    recipeName: str
    description: str
    prepTime: int
    cookTime: int
    servings: int
    ingredientsUsed: int
    ingredients: list[Ingredient]
    instructions: list[str]
    category: RecipeCategory
    imageUrl: Optional[str] = None
    poolId: Optional[str] = None
    # Defaults to empty because the AI response has no tags
    dietaryRestrictions: list[str] = []
    # Only filled in on the family list, never saved
    ownerId: Optional[str] = None
    ownerName: Optional[str] = None
