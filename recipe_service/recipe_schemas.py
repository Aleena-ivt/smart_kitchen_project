from pydantic import BaseModel, field_validator
from typing import List, Optional


class RecipeBase(BaseModel):
    title: str
    description: Optional[str] = None
    ingredients: List[str]
    steps: List[str]


class RecipeCreate(RecipeBase):
    @field_validator('ingredients')
    @classmethod
    def check_edibility(cls, ingredients: List[str]) -> List[str]:
        forbidden_items = [
            "бензин", "стекло", "яд", "мыло", "порох", "ртуть", "кислота",
            "мышьяк", "асфальт", "бетон", "кирпич", "пластик", "резина",
            "клей", "краска", "растворитель", "цемент", "гвозди", "проволока",
            "динамит", "тротил", "уран", "плутоний", "ацетон", "керосин", "мухомор","поганка"
        ]

        for item in ingredients:
            if any(forbidden in item.lower() for forbidden in forbidden_items):
                raise ValueError(f"Ингредиент '{item}' не является съедобным или опасен для здоровья!")

            if len(item) > 50:
                raise ValueError("Название ингредиента слишком длинное (максимум 50 символов).")

        return ingredients


class RecipeResponse(RecipeBase):
    id: int
    author_email: str

    class Config:
        from_attributes = True