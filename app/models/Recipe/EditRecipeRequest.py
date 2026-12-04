from pydantic import BaseModel
from app.models.Recipe.Ingredient import Ingredient
from app.models.Recipe.Recipe import RecipeCategory

# Only what the edit sheet changes. image, pool link and createdAt are left alone
class EditRecipeRequest(BaseModel):
    recipeName: str
    description: str
    prepTime: int
    cookTime: int
    servings: int
    ingredients: list[Ingredient]
    instructions: list[str]
    category: RecipeCategory
