from pydantic import BaseModel, field_validator
from typing import List, Optional


class IngredientItem(BaseModel):
    name: str
    amount: float
    unit: str = "г"  # По умолчанию граммы


class RecipeBase(BaseModel):
    title: str
    description: Optional[str] = None
    ingredients: List[IngredientItem]  # <-- Изменили тип
    steps: List[str]


class RecipeCreate(RecipeBase):
    @field_validator('ingredients')
    @classmethod
    def check_edibility(cls, ingredients: List[IngredientItem]) -> List[IngredientItem]:
        forbidden_items = ["бензин", "стекло", "яд", "мыло", "порох", "ртуть", "кислота", "мышьяк", "асфальт", "бетон",
                           "кирпич", "пластик", "резина", "клей", "краска", "растворитель", "цемент", "гвозди",
                           "проволока", "динамит", "тротил", "уран", "плутоний", "ацетон", "керосин", "мухомор", "поганка"]

        for item in ingredients:
            if any(forbidden in item.name.lower() for forbidden in forbidden_items):
                raise ValueError(f"Ингредиент '{item.name}' не является съедобным или опасен для здоровья!")
        return ingredients


class RecipeResponse(RecipeBase):
    id: int
    author_email: str

    class Config:
        from_attributes = True
        from_attributes = True